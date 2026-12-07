import random

LEVEL_DIFFICULTY = {"easy": 10, "medium": 5, "hard": 3}
MAX_RANGE = 100


class NumberGuessingGame:
    def __init__(self, level: str, max_range: int = MAX_RANGE):
        self.max_range = max_range
        self.target_number = random.randint(1, max_range)
        self.level = level

    def read_guess(self) -> int:
        while True:
            try:
                guess = int(input("Enter your guess: "))
            except ValueError:
                print("Please enter a whole number.")
                continue

            if 1 <= guess <= self.max_range:
                return guess
            print(f"Please enter a number from 1 to {self.max_range}.")

    def play(self):
        chances = LEVEL_DIFFICULTY[self.level]
        print(f"Great! You have selected the {self.level.capitalize()} difficulty level.")
        print(f"You have {chances} chances. Let's start the game!")

        for attempt in range(1, chances + 1):
            guess = self.read_guess()
            if guess == self.target_number:
                print(
                    f"Congratulations! You guessed the correct number in "
                    f"{attempt} attempt{'s' if attempt != 1 else ''}."
                )
                return

            direction = "greater" if guess < self.target_number else "less"
            chances_left = chances - attempt
            print(
                f"Incorrect! The number is {direction} than {guess}. "
                f"{chances_left} chance{'s' if chances_left != 1 else ''} left."
            )

        print(f"Game over! The number was {self.target_number}.")
