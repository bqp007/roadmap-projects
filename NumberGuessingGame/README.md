# Number Guessing Game

A command-line game in which the computer picks a random number and the player tries to guess it within a limited number of chances. Built for the [Number Guessing Game](https://roadmap.sh/projects/number-guessing-game) project on roadmap.sh.

Written in Python using only the standard library, with no external packages.

## Requirements

- Python 3.7 or newer (`python3 --version` to check)

## Usage

From this folder:

```bash
python3 main.py
```

Or add an alias to `~/.zshrc` or `~/.bashrc` so you can start it from anywhere:

```bash
alias number-guessing-game='python3 "/full/path/to/NumberGuessingGame/main.py"'
```

The game asks for two kinds of input:

- **Difficulty:** type `1`, `2` or `3` and press Enter.
- **Guess:** type a whole number from 1 to 100 and press Enter.

If you type anything else, the game says what it expects and asks again. Only valid guesses use up a chance.

To quit before the game ends, press `Ctrl+C`.

## How the game works

1. The computer picks a random number between 1 and 100.
2. You choose a difficulty level, which sets the number of chances:

   | Level | Chances |
   | --- | --- |
   | Easy | 10 |
   | Medium | 5 |
   | Hard | 3 |

3. You enter a guess.
4. If the guess is wrong, the game says whether the number is greater or less than your guess, and how many chances you have left.
5. If the guess is right, the game congratulates you and shows how many attempts it took.
6. The game ends when you guess the number or run out of chances. If you run out, the game shows the number.

## Example

```text
$ python3 main.py
Welcome to the Number Guessing Game!
I'm thinking of a number between 1 and 100.
Guess it before you run out of chances.

Please select the difficulty level:
1. Easy (10 chances)
2. Medium (5 chances)
3. Hard (3 chances)
Enter your choice: 2
Great! You have selected the Medium difficulty level.
You have 5 chances. Let's start the game!
Enter your guess: 50
Incorrect! The number is less than 50. 4 chances left.
Enter your guess: 25
Incorrect! The number is greater than 25. 3 chances left.
Enter your guess: 35
Incorrect! The number is less than 35. 2 chances left.
Enter your guess: 30
Congratulations! You guessed the correct number in 4 attempts.
```

## Project structure

```text
main.py        Command-line entry point: shows the welcome message, asks for the difficulty and starts a game
game.py        NumberGuessingGame: picks the number, reads guesses and runs one game
test_game.py   Tests for NumberGuessingGame
```

Run the tests from this folder:

```bash
python3 -m unittest -v
```

## Optional features

- [ ] Play several rounds, asking after each round whether to play again.
- [ ] Time how long the player takes to guess the number.
- [ ] Give hints when the player is stuck.
- [ ] Keep a high score for each difficulty level: the fewest attempts it took to guess the number.
