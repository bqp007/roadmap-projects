def describe(event) -> str:
    if not isinstance(event, dict):
        return "Cannot identify event"
    
    event_type = event.get("type", "")
    repo = (event.get("repo") or {}).get("name", "unknown repo")
    payload = event.get("payload") or {}
    
    if event_type == "PushEvent":
        branch = (payload.get("ref") or "").removeprefix("refs/heads/")
        
        return f"Pushed to {repo} ({branch})"
    
    elif event_type == "PullRequestEvent":
        action = payload.get("action") or ""
        number = payload.get("number") or "?"
        
        return f"{action.capitalize()} pull request #{number} in {repo}"
        
    elif event_type == "IssuesEvent":
        action = payload.get("action") or ""
        number = (payload.get("issue") or {}).get("number", "?")

        return f"{action.capitalize()} issue #{number} in {repo}"

    elif event_type == "IssueCommentEvent":
        issue = payload.get("issue") or {}
        number = issue.get("number", "?")
        # GitHub also sends this event for pull request comments; only those have "pull_request".
        target = "pull request" if "pull_request" in issue else "issue"

        return f"Commented on {target} #{number} in {repo}"

    elif event_type == "WatchEvent":
        
        return f"Starred {repo}"
    
    elif event_type == "CreateEvent":
        ref_type = payload.get("ref_type") or ""
        
        if ref_type == "repository":
            return f"Created repository {repo}"

        branch = payload.get("ref") or ""
        
        return f"Created {ref_type} {branch} in {repo}"
        
    elif event_type == "DeleteEvent":
        ref_type = payload.get("ref_type") or ""
        branch = payload.get("ref") or ""
        
        return f"Deleted {ref_type} {branch} in {repo}"
    
    else:
        
        return f"{event_type.removesuffix('Event')} in {repo}"