from __future__ import annotations

import base64
import time
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx

from app.github.auth import generate_github_app_jwt


class GitHubAPIClient:
    def __init__(self, base_url: str = "https://api.github.com") -> None:
        self.base_url = base_url
        self._tokens: dict[int, tuple[str, float]] = {}

    async def get_installation_access_token(self, installation_id: int) -> str:
        cached = self._tokens.get(installation_id)
        if cached and cached[1] > time.time() + 60:
            return cached[0]
        jwt_token = generate_github_app_jwt()

        url = f"{self.base_url}/app/installations/{installation_id}/access_tokens"

        headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, headers=headers)

        response.raise_for_status()
        data = response.json()
        if data.get("expires_at"):
            expiry = (
                datetime.fromisoformat(data["expires_at"]).astimezone(UTC).timestamp()
            )
            if expiry <= time.time():
                raise ValueError("Expired installation token")
            self._tokens[installation_id] = (data["token"], expiry)
        return data["token"]

    async def get_pull_request(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        installation_id: int,
    ) -> dict[str, Any]:
        token = await self.get_installation_access_token(installation_id)

        url = f"{self.base_url}/repos/{owner}/{repo}/pulls/{pull_number}"

        headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers=headers)

        response.raise_for_status()
        return response.json()

    async def get_pull_request_files(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        installation_id: int,
    ) -> list[dict[str, Any]]:
        token = await self.get_installation_access_token(installation_id)

        url = f"{self.base_url}/repos/{owner}/{repo}/pulls/{pull_number}/files"

        headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        all_files: list[dict[str, Any]] = []
        page = 1

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                response = await client.get(
                    url,
                    headers=headers,
                    params={"per_page": 100, "page": page},
                )
                response.raise_for_status()
                batch = response.json()

                if not batch:
                    break

                all_files.extend(batch)

                if len(batch) < 100:
                    break

                if page >= 30:
                    raise ValueError("File pagination limit")
                page += 1

        return all_files

    async def get_repository_file_content(
        self,
        owner: str,
        repo: str,
        path: str,
        ref: str,
        installation_id: int,
    ) -> str | None:
        token = await self.get_installation_access_token(installation_id)

        url = f"{self.base_url}/repos/{owner}/{repo}/contents/{quote(path, safe='/')}"

        headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                url,
                headers=headers,
                params={"ref": ref},
            )

        if response.status_code == 404:
            return None

        response.raise_for_status()
        data = response.json()

        content = data.get("content")
        encoding = data.get("encoding")

        if not content or encoding != "base64":
            return None

        decoded = base64.b64decode(content)
        try:
            return decoded.decode("utf-8")
        except UnicodeDecodeError:
            return None

    async def update_issue_comment(
        self,
        owner: str,
        repo: str,
        comment_id: int,
        installation_id: int,
        body: str,
    ) -> dict[str, Any]:
        token = await self.get_installation_access_token(installation_id)

        url = f"{self.base_url}/repos/{owner}/{repo}/issues/comments/{comment_id}"

        headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.patch(
                url,
                headers=headers,
                json={"body": body},
            )

        response.raise_for_status()
        return response.json()

    async def _comments(
        self,
        owner: str,
        repo: str,
        resource: str,
        installation_id: int,
        payload: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        token = await self.get_installation_access_token(installation_id)
        url = f"{self.base_url}/repos/{owner}/{repo}/{resource}/comments"
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        }
        async with httpx.AsyncClient(timeout=30.0, headers=headers) as client:
            if payload is not None:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                return [response.json()]
            comments: list[dict[str, Any]] = []
            while True:
                response = await client.get(
                    url, params={"per_page": 100, "page": len(comments) // 100 + 1}
                )
                response.raise_for_status()
                batch = response.json()
                comments.extend(batch)
                if len(comments) >= 10000:
                    raise ValueError("Comment pagination limit")
                if len(batch) < 100:
                    return comments

    async def list_issue_comments(
        self, owner: str, repo: str, issue_number: int, installation_id: int
    ) -> list[dict[str, Any]]:
        return await self._comments(
            owner, repo, f"issues/{issue_number}", installation_id
        )

    async def list_review_comments(
        self, owner: str, repo: str, pull_number: int, installation_id: int
    ) -> list[dict[str, Any]]:
        return await self._comments(
            owner, repo, f"pulls/{pull_number}", installation_id
        )

    async def create_issue_comment(
        self, owner: str, repo: str, issue_number: int, installation_id: int, body: str
    ) -> dict[str, Any]:
        return (
            await self._comments(
                owner, repo, f"issues/{issue_number}", installation_id, {"body": body}
            )
        )[0]

    async def create_pull_request_review_comment(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        installation_id: int,
        body: str,
        commit_id: str,
        path: str,
        line: int,
    ) -> dict[str, Any]:
        return (
            await self._comments(
                owner,
                repo,
                f"pulls/{pull_number}",
                installation_id,
                {
                    "body": body,
                    "commit_id": commit_id,
                    "path": path,
                    "line": line,
                    "side": "RIGHT",
                },
            )
        )[0]
