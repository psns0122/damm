from langchain.tools import tool


class CalculatePrimeSumTool:
    def build(self):
        @tool
        def calculate_prime_sum(start: int, end: int) -> str:
            """Calculate the sum of prime numbers in a range."""
            def is_prime(n: int) -> bool:
                if n < 2:
                    return False
                for i in range(2, int(n ** 0.5) + 1):
                    if n % i == 0:
                        return False
                return True

            return str(sum(n for n in range(start, end + 1) if is_prime(n)))

        return calculate_prime_sum
