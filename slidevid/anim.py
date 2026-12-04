def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def ss(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)

EASE = {
    'linear': lambda x: x,
    'out': lambda x: 1 - (1 - x) ** 3,
    'inout': lambda x: 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2,
    'back': lambda x: 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2,
    'quint': lambda x: 1 - (1 - x) ** 5,
    'bounce': lambda x: (7.5625 * x * x if x < 1 / 2.75 else 7.5625 * (x - 1.5 / 2.75) ** 2 + 0.75 if x < 2 / 2.75
                         else 7.5625 * (x - 2.25 / 2.75) ** 2 + 0.9375 if x < 2.5 / 2.75 else 7.5625 * (x - 2.625 / 2.75) ** 2 + 0.984375),
}

def ease(name, x):
    return EASE.get(name, EASE['out'])(clamp(x))
