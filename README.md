# GitHub User Activity CLI

A small command-line tool that fetches the recent public activity of a GitHub user and prints it in the terminal.

The project practises three skills: calling a web API, handling JSON data, and building a simple CLI application.

Project idea from [roadmap.sh](https://roadmap.sh/projects/github-user-activity).

## Requirements

- Python 3.9 or newer (`python3 --version` to check)
- No external packages: the GitHub API is called with the standard library (`urllib`), as the project rules require

## Usage

```bash
github-activity <username>
```

The tool calls the GitHub events endpoint for that user:

```text
https://api.github.com/users/<username>/events
```

Example: `https://api.github.com/users/kamranahmedse/events`

The endpoint needs no login. It returns the user's public events from the last 90 days, newest first.

## Example output

```text
$ github-activity kamranahmedse
- Pushed 3 commits to kamranahmedse/developer-roadmap
- Opened a new issue in kamranahmedse/developer-roadmap
- Starred kamranahmedse/developer-roadmap
- ...
```

## Error handling

The tool must fail gracefully, with a clear one-line message and a non-zero exit status, when:

- no username is given, or more than one
- the user does not exist (HTTP 404)
- the API rate limit is reached (HTTP 403 or 429; the unauthenticated limit is 60 requests per hour)
- the network is down or the API returns an error
- the response is not valid JSON

A user with no recent public activity is not an error: the tool says so and exits normally.

## Scope

Required:

1. Take the GitHub username as a command-line argument.
2. Fetch the user's recent activity from the GitHub API.
3. Display the activity in the terminal.
4. Handle errors gracefully.
5. Use no external libraries or frameworks to fetch the activity.

Optional extensions:

- Filter the activity by event type (for example, only pushes)
- Show the activity in a more structured format (grouped by repository, or as a table)
- Cache responses to avoid repeated API calls
- Use other GitHub API endpoints to show more about the user or their repositories

## References

- [GitHub REST API: events](https://docs.github.com/en/rest/activity/events)
- [GitHub event types](https://docs.github.com/en/rest/using-the-rest-api/github-event-types)
- [GitHub REST API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
