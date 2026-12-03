# GitHub User Activity CLI

A small command-line tool that fetches a GitHub user's recent public activity and prints it in the terminal.

Written in Python using only the standard library, with no external packages. Built for the [GitHub User Activity](https://roadmap.sh/projects/github-user-activity) project on roadmap.sh.

## Requirements

- Python 3.9 or newer (`python3 --version` to check)

## Usage

From this folder:

```bash
python3 main.py <username>
```

Or add an alias to `~/.zshrc` or `~/.bashrc` so you can run it from anywhere:

```bash
alias github-activity='python3 "/full/path/to/GitHubActivity/main.py"'
```

The examples below use the alias.

## Example

```text
$ github-activity sindresorhus
Fetching activity for sindresorhus...
- Pushed to sindresorhus/type-fest (main)
- Commented on pull request #1120 in vadimdemedes/ink
- Release in sindresorhus/globals
- Merged pull request #4070 in sindresorhus/eslint-plugin-unicorn
- Closed issue #4069 in sindresorhus/eslint-plugin-unicorn
- Created branch ss/investigate-issue-4069 in sindresorhus/eslint-plugin-unicorn
```

The output is shortened here. The tool prints up to 30 events.

A user with no recent activity is not an error:

```text
$ github-activity octocat
Fetching activity for octocat...
No recent public activity for octocat.
```

## Supported events

| Event | Example line |
|---|---|
| `PushEvent` | `Pushed to owner/repo (main)` |
| `PullRequestEvent` | `Opened pull request #3 in owner/repo` |
| `IssuesEvent` | `Closed issue #12 in owner/repo` |
| `IssueCommentEvent` | `Commented on issue #12 in owner/repo` |
| `WatchEvent` | `Starred owner/repo` |
| `CreateEvent` | `Created branch dev in owner/repo` |
| `DeleteEvent` | `Deleted branch dev in owner/repo` |
| Any other type | The type name and the repository, such as `Release in owner/repo` |

Push lines show the branch, not the number of commits, because the API no longer includes the commit count.

## Errors

Errors go to stderr as one line starting with `Error:`, and the exit status is 1. Event lines go to stdout, so you can pipe or save them.

```text
$ github-activity
Error: Expected exactly one username. usage: github-activity <username>

$ github-activity -bad
Error: Invalid username: '-bad'.

$ github-activity this-user-does-not-exist-zz9
Fetching activity for this-user-does-not-exist-zz9...
Error: User this-user-does-not-exist-zz9 not found.
```

Rate limits, network failures, timeouts, interrupted downloads and invalid responses are reported the same way.

## API limits

The tool calls `https://api.github.com/users/<username>/events/public` without logging in.

- GitHub allows 60 requests per hour without a login. Each run uses one.
- Only events from the last 30 days are included.
- New activity can take from 30 seconds to 6 hours to appear.

## Project structure

```text
main.py         Command-line entry point: checks the username, prints results, returns the exit status
github_api.py   Fetches the events and turns failures into GitHubError
formatter.py    Turns one event into one line of text
```

## References

- [GitHub REST API: events](https://docs.github.com/en/rest/activity/events)
- [GitHub event types](https://docs.github.com/en/rest/using-the-rest-api/github-event-types)
- [GitHub REST API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
