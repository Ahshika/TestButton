"""A tiny calculator to try TestButton on. Dividing by zero crashes it on purpose, so one example scenario fails."""
first = input("First number: ")
sign = input("Sign (+ or /): ")
second = input("Second number: ")

if not (first.isdigit() and second.isdigit()):
    print("Numbers only, please")
elif sign == "+":
    print("Result:", int(first) + int(second))
elif sign == "/":
    print("Result:", int(first) / int(second))
else:
    print("Unknown sign")
