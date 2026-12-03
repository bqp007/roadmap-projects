import json
import re
from datetime import datetime
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

GITHUB_USERNAME_RE = re.compile(r"(?!.*--)[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")


class GitHubError(Exception):
    pass


def fetch_events(username: str) -> list:
    """
    Fetches the public events for a given GitHub username.

    Args:
        username (str): The GitHub username.
    """
    
    url = f"https://api.github.com/users/{username}/events/public"
    request = Request(url, headers={"User-Agent": "github-activity-cli", "Accept": "application/vnd.github+json"})
    
    try:
        with urlopen(request, timeout=10) as response:
            if response.status == 200:
                try:
                    data = json.load(response)
                    if isinstance(data, list):
                        return data
                    else:
                        raise GitHubError("Invalid response from GitHub.")
                        
                except json.JSONDecodeError as e:
                    raise GitHubError("Invalid response from GitHub.") from e
            else:
                raise GitHubError(f"GitHub API error: {response.status} - {response.reason}")
                
    except HTTPError as e:
        error_message = e.msg
        if e.code == 404:
            error_message = f"User {username} not found."

        elif e.code in (403, 429):
            remaining_quota = e.headers.get("X-RateLimit-Remaining")
            reset_raw = e.headers.get("X-RateLimit-Reset")
            
            if remaining_quota == "0" and reset_raw and reset_raw.isdigit():
                reset_time = datetime.fromtimestamp(int(reset_raw)).strftime("%H:%M")
                error_message = f"GitHub API rate limit reached. Try again after {reset_time}."
            elif e.code == 429 or remaining_quota == "0":
                error_message = "GitHub API rate limit reached. Try again shortly."
            else:
                error_message = "Access forbidden by GitHub API (403)."
        else:
            error_message = f"GitHub API error: {e.code} - {e.msg}"
            
        raise GitHubError(error_message) from e
    except URLError as e:
        raise GitHubError(
            f"Network error while fetching events for user {username}: {e.reason}"
        ) from e
    except TimeoutError as e:
        raise GitHubError(
            "Request to GitHub timed out."
        ) from e
    except (OSError, HTTPException)  as e:
        raise GitHubError(
            "Connection to GitHub was interrupted. Please try again."
        ) from e