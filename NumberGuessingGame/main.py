from game import LEVEL_DIFFICULTY, MAX_RANGE, NumberGuessingGame


def choose_level() -> str:
    levels = list(LEVEL_DIFFICULTY)
    print("Please select the difficulty level:")
    for number, level in enumerate(levels, start=1):
        print(f"{number}. {level.capitalize()} ({LEVEL_DIFFICULTY[level]} chances)")

    while True:
        choice = input("Enter your choice: ").strip()
        if choice in {str(number) for number in range(1, len(levels) + 1)}:
            return levels[int(choice) - 1]
        print(f"Please enter a number from 1 to {len(levels)}.")


def main():
    print("Welcome to the Number Guessing Game!")
    print(f"I'm thinking of a number between 1 and {MAX_RANGE}.")
    print("Guess it before you run out of chances.")
    print()
    level = choose_level()
    NumberGuessingGame(level, MAX_RANGE).play()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye!")
