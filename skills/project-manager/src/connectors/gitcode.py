import requests
import logging
import json
import os

class GitCodeConnector:
    """
    Connects to GitCode API (GitLab/GitHub hybrid compatible).
    Requires GITCODE_TOKEN env var.
    """
    def __init__(self, logger=None, base_url="https://api.gitcode.com/api/v5"):
        self.logger = logger or logging.getLogger(__name__)
        self.base_url = base_url.rstrip('/')
        self.token = os.environ.get("GITCODE_TOKEN")
        
    def _headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

    def create_repo(self, repo_path, description=None, private=True):
        """
        Creates a new project in GitCode.
        repo_path: "owner/repo" or "repo"
        """
        parts = repo_path.split('/')
        if len(parts) == 2:
            owner, name = parts
        else:
            owner = None
            name = repo_path

        data = {
            "name": name,
            "private": private,
            "description": description or ""
        }
        
        # GitCode API v5 quirk: 
        # Attempt to create in user namespace first if owner is provided but org fails.
        url = f"{self.base_url}/user/repos"
        
        try:
            # First try user namespace as it's most common for individual tokens
            self.logger.info(f"Attempting to create repo '{name}' in user namespace...")
            res = requests.post(url, headers=self._headers(), json=data)
            
            if res.status_code == 400 and owner:
                self.logger.warning(f"User namespace creation failed. Trying org namespace '{owner}'...")
                url = f"{self.base_url}/orgs/{owner}/repos"
                res = requests.post(url, headers=self._headers(), json=data)
            
            if res.status_code == 201 or res.status_code == 200:
                self.logger.info(f"Successfully created repo: {name}")
                return res.json()
            else:
                self.logger.error(f"Failed to create repo. Status: {res.status_code}, Response: {res.text}")
                res.raise_for_status()
        except Exception as e:
            self.logger.error(f"Error during repo creation: {e}")
            raise e

    def create_label(self, repo, name, color, description=None):
        url = f"{self.base_url}/repos/{repo}/labels"
        safe_color = f"#{color}" if not color.startswith("#") else color
        params = {"name": name, "color": safe_color}
        if description: params["description"] = description
            
        try:
            res = requests.post(url, headers=self._headers(), params=params)
            if res.status_code in [422, 409]: 
                return None
            res.raise_for_status()
            return res.json()
        except Exception as e:
            self.logger.error(f"Failed to create label {name}: {e}")
            return None

    def check_auth(self):
        if not self.token: return False
        try:
            res = requests.get(f"{self.base_url}/user", headers=self._headers())
            return res.status_code == 200
        except: return False

    def fetch_issues(self, repo, state="opened", labels=None, limit=100):
        state_map = {"open": "opened", "closed": "closed", "all": "all"}
        api_state = state_map.get(state, "opened")
        url = f"{self.base_url}/repos/{repo}/issues"
        
        all_issues = []
        page = 1
        per_page = 100
        
        while len(all_issues) < limit:
            params = {"state": api_state, "per_page": per_page, "page": page}
            if labels: params["labels"] = ",".join(labels)
            try:
                res = requests.get(url, headers=self._headers(), params=params)
                res.raise_for_status()
                data = res.json()
                if not data: break
                for item in data:
                    if len(all_issues) >= limit: break
                    all_issues.append({
                        "number": item.get("iid"), "title": item.get("title"),
                        "state": item.get("state"), "labels": item.get("labels", []),
                        "assignees": item.get("assignees", []), "createdAt": item.get("created_at")
                    })
                if len(data) < per_page: break
                page += 1
            except: break
        return all_issues

    def create_issue(self, repo, title, body, labels=None, assignees=None):
        url = f"{self.base_url}/repos/{repo}/issues"
        data = {"title": title, "body": body}
        if labels:
            data["labels"] = ",".join(labels) if isinstance(labels, list) else labels
        try:
            res = requests.post(url, headers=self._headers(), json=data)
            if res.status_code == 400:
                data["description"] = data.pop("body")
                res = requests.post(url, headers=self._headers(), json=data)
            res.raise_for_status()
            return res.json()
        except Exception as e:
            self.logger.error(f"Failed to create issue at {url}: {e}")
            raise e

    def close_issue(self, repo, issue_number, comment=None):
        encoded_repo = repo.replace("/", "%2F")
        url = f"{self.base_url}/projects/{encoded_repo}/issues/{issue_number}"
        try:
            res = requests.put(url, headers=self._headers(), json={"state_event": "close"})
            res.raise_for_status()
            if comment:
                requests.post(f"{url}/notes", headers=self._headers(), json={"body": comment})
            return res.json()
        except Exception as e:
            self.logger.error(f"Failed to close issue: {e}")
            raise e
