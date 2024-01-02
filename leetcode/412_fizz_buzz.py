# 412. Fizz Buzz (easy)

def fizzBuzz(n):
    out = []
    for i in range(1, n + 1):
        s = "Fizz" * (i % 3 == 0) + "Buzz" * (i % 5 == 0)
        out.append(s or str(i))
    return out


if __name__ == "__main__":
    print("\n".join(fizzBuzz(100)))
