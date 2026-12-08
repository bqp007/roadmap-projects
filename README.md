# roadmap.sh projects

My solutions to the [roadmap.sh](https://roadmap.sh/projects) project list, built to learn software engineering step by step.

Each project has its own folder and README, and works independently of the others.

## Projects

| Project | What it does | Practises | Built with |
| --- | --- | --- | --- |
| [GitHub User Activity](GitHubActivity/) ([brief](https://roadmap.sh/projects/github-user-activity)) | Prints a GitHub user's recent public activity in the terminal | Web APIs, JSON, error handling, CLI design | Python standard library |
| [Task Tracker](TaskTracker/) ([brief](https://roadmap.sh/projects/task-tracker)) | Tracks to-do, in-progress and finished tasks from the terminal | CLI design, JSON file storage, input validation | Python standard library |
| [Expense Tracker](ExpenseTracker/) ([brief](https://roadmap.sh/projects/expense-tracker)) | Records expenses with optional categories, shows totals overall, by month or by category, and exports them to CSV | CLI design, JSON file storage, input validation, money in cents, testing | Python standard library |
| [Number Guessing Game](NumberGuessingGame/) ([brief](https://roadmap.sh/projects/number-guessing-game)) | Picks a random number from 1 to 100 for the player to guess, with fewer chances at harder levels | CLI design, input validation, game loops, testing | Python standard library |
| [Weather API](WeatherAPI/) ([brief](https://roadmap.sh/projects/weather-api-wrapper-service)) | Returns the current weather for a city as JSON, with data fetched from Visual Crossing and cached in Redis | Web APIs, HTTP status codes, caching, rate limiting, environment variables, error handling, testing | Flask, Redis, Flask-Limiter, requests |
| [Blogging Platform API](BlogPlatformAPI/) ([brief](https://roadmap.sh/projects/blogging-platform-api)) | Creates, lists, searches, replaces and deletes blog posts through a REST API, with posts kept in a JSON file | REST API design, HTTP methods and status codes, request validation, JSON file storage, testing | FastAPI, Pydantic |
| [E-Commerce API](eCommerce_project/) ([brief](https://roadmap.sh/projects/ecommerce-api)) | Online shop backend with a cart, Stripe test payments and admin pages | API and database design, authentication, payments, testing | FastAPI, PostgreSQL, Stripe |

## Run a project

For example, GitHub User Activity:

```bash
git clone https://github.com/bqp007/roadmap-projects.git
cd roadmap-projects/GitHubActivity
python3 main.py <username>
```

Projects built with the Python standard library run as shown. The others list their packages in a `requirements.txt` or a `pyproject.toml` and may need more setup, such as an API key or a database; see each project's README for its requirements and usage.
