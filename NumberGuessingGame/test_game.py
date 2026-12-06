import io
import random
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from game import NumberGuessingGame


def play(level, target, inputs):
    """Play one game with a fixed target number and typed inputs; return the printed output."""
    with patch("game.random.randint", return_value=target):
        game = NumberGuessingGame(level)
    output = io.StringIO()
    with patch("builtins.input", side_effect=inputs), redirect_stdout(output):
        game.play()
    return output.getvalue()


class PlayTest(unittest.TestCase):
    def test_correct_first_guess_wins_in_one_attempt(self):
        output = play("easy", 42, ["42"])

        self.assertIn("You guessed the correct number in 1 attempt.", output)

    def test_wrong_guesses_say_greater_or_less_and_count_attempts(self):
        output = play("medium", 30, ["50", "25", "30"])

        self.assertIn("The number is less than 50. 4 chances left.", output)
        self.assertIn("The number is greater than 25. 3 chances left.", output)
        self.assertIn("You guessed the correct number in 3 attempts.", output)

    def test_running_out_of_chances_loses_and_shows_the_number(self):
        output = play("hard", 30, ["1", "2", "3"])

        self.assertIn("1 chance left.", output)
        self.assertIn("0 chances left.", output)
        self.assertIn("Game over! The number was 30.", output)
        self.assertNotIn("Congratulations", output)

    def test_each_level_gives_its_number_of_chances(self):
        for level, chances in [("easy", 10), ("medium", 5), ("hard", 3)]:
            with self.subTest(level=level):
                # One more wrong guess than allowed: the game must stop before using it.
                inputs = ["1"] * (chances + 1)
                output = play(level, 30, inputs)

                self.assertEqual(output.count("Incorrect!"), chances)
                self.assertIn("Game over!", output)

    def test_invalid_guesses_are_rejected_without_using_a_chance(self):
        output = play("hard", 30, ["abc", "", "0", "101", "-5", "30"])

        self.assertEqual(output.count("Please enter a whole number."), 2)
        self.assertEqual(output.count("Please enter a number from 1 to 100."), 3)
        self.assertIn("You guessed the correct number in 1 attempt.", output)


class TargetNumberTest(unittest.TestCase):
    def test_target_is_between_1_and_max_range_inclusive(self):
        random.seed(0)
        targets = {NumberGuessingGame("easy", max_range=3).target_number for _ in range(200)}

        self.assertEqual(targets, {1, 2, 3})


if __name__ == "__main__":
    unittest.main()
