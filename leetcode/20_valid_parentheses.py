# 20. Valid Parentheses (easy)
# got this wrong the first time, forgot about the leftover stack case

def is_valid(s):
    stack = []
    pairs = {")": "(", "]": "[", "}": "{"}
    for c in s:
        if c in pairs:
            if not stack or stack.pop() != pairs[c]:
                return False
        else:
            stack.append(c)
    return not stack


print(is_valid("()[]{}"))  # True
print(is_valid("(]"))      # False
print(is_valid("(("))      # False
