import sys

from formatter import describe
from github_api import GITHUB_USERNAME_RE, GitHubError, fetch_events


def parse_username(args: list) -> str:
    """
    Parses the GitHub username from the command line arguments.

    Args:
        args (list): The list of command line arguments.
    """
    if len(args) != 1:
        raise ValueError("Expected exactly one username. usage: github-activity <username>")
    
    username = args[0]
    
    is_valid = GITHUB_USERNAME_RE.fullmatch(username) is not None
    
    if is_valid:
        return username
    else:
        raise ValueError(f"Invalid username: {username!r}.")


def main(argv: list) -> int:
    try:
        username = parse_username(argv)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    
    print(f"Fetching activity for {username}...", file=sys.stderr)
    try:
        events = fetch_events(username)
        if not events:
            print(f"No recent public activity for {username}.")
            return 0
        
    except GitHubError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    
    for event in events:
        print(f"- {describe(event)}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))