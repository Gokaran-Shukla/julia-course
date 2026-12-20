---
title: Numbers, Types and Variables
part: Part I · Foundations
focus: ★★★ Core
time: 9 h
summary: Variables as names bound to values; integers of every size, two's complement and silent overflow, checked arithmetic and BigInt; integer division and the four rounding divisions; floating-point numbers (IEEE 754), machine epsilon, Inf, NaN and signed zero, why 0.1 + 0.2 ≠ 0.3 and how to compare floats; catastrophic cancellation; BigFloat; rationals, complex numbers and irrational constants; the numeric type tree (Number, Real, Integer, AbstractFloat); conversion, rounding and promotion in mixed arithmetic; ==, === and isequal; naming conventions and constants. Project: a floating-point laboratory that measures machine constants and finds where the harmonic series "converges".
---

Numbers are where every scientific program starts, and they are where many subtle bugs live: a counter that silently wraps around to a negative number, a loop that never ends because a floating-point value never exactly reaches its target, a formula that loses all its digits to cancellation. Julia gives you the same machine numbers as C and Fortran (so numeric code is fast), plus exact rationals, arbitrary-precision integers and floats, and complex numbers, all working together through **promotion**. This module explains each of them and the rules that combine them.

## 2.1 Variables are names

A Julia variable is a **name bound to a value**. Assignment `x = value` attaches the name to the value; it does not copy anything into a box called `x`. For numbers the difference is invisible, but for arrays it matters enormously, so it is worth getting the picture right from the start:

:::mem Assignment binds names to values; for arrays, two names can share one object
```julia
x = 1
y = x
x = 2
v = [1, 2, 3]
w = v
w[1] = 99
```
@ 1 | x = 1: the name x is bound to the integer 1
stack Main
  x : Int64 = 1 *
@ 2 | y = x: y is bound to the same value, 1
stack Main
  x : Int64 = 1
  y : Int64 = 1 *
@ 3 | x = 2 rebinds x to a new value; y is unaffected
stack Main
  x : Int64 = 2 *
  y : Int64 = 1
@ 4 | [1, 2, 3] creates an array object; v is bound to it
stack Main
  x : Int64 = 2
  y : Int64 = 1
  v : Vector{Int64} -> #a1 *
heap
  #a1 : Vector{Int64} = 1 | 2 | 3 *
@ 5 | w = v binds w to the SAME array: no copy is made
stack Main
  x : Int64 = 2
  y : Int64 = 1
  v : Vector{Int64} -> #a1
  w : Vector{Int64} -> #a1 *
heap
  #a1 : Vector{Int64} = 1 | 2 | 3
@ 6 | w[1] = 99 modifies that one array, so v sees the change too
stack Main
  x : Int64 = 2
  y : Int64 = 1
  v : Vector{Int64} -> #a1
  w : Vector{Int64} -> #a1
heap
  #a1 : Vector{Int64} = 99 | 2 | 3 *
:::

```julia
v = [1, 2, 3]
w = v              # w and v are two names for one array
w[1] = 99
println(v)         # [99, 2, 3]
u = copy(v)        # an independent copy
u[2] = -1
println(v, " ", u)
println(w === v, " ", u === v)   # === asks "is this the same object?"
```

`x = 2` never modifies the value 1; it rebinds the name. `w[1] = 99`, by contrast, **mutates** the array object, and every name bound to it sees the change. Numbers are immutable, so sharing them is never visible; arrays (and other mutable objects, Module 7) can be shared, which is efficient and occasionally surprising. Module 6 returns to this in depth.

## 2.2 Integers

Julia has signed and unsigned integers of 8, 16, 32, 64 and 128 bits. **`Int`** is the default integer type, an alias for `Int64` on 64-bit machines (and `Int32` on 32-bit ones); integer literals such as `42` are `Int`.

```julia
for T in (Int8, Int16, Int32, Int64, Int128, UInt8, UInt64)
    println(rpad(string(T), 8), typemin(T), " … ", typemax(T))
end
println(Int === Int64)
println(typeof(0x1f), " ", typeof(0x100), " ", typeof(0b1010))   # hex and binary literals are unsigned
println(bitstring(Int8(5)), "  ", bitstring(Int8(-5)))
```

Signed integers use **two's complement**: the top bit has weight −2ⁿ⁻¹, so `-5` as an `Int8` is `11111011`. Hexadecimal (`0x…`) and binary (`0b…`) literals produce **unsigned** integers of the smallest size that holds all the digits written, which is convenient for bit masks. Click the bits below to see how the same pattern reads as signed and unsigned:

:::widget intbits bits=8
:::

### Overflow wraps around silently

Machine integers have a fixed size, and when a result doesn't fit, Julia does what the hardware does: it **wraps around**, with no error.

```julia
x = typemax(Int)
println(x)
println(x + 1)               # wraps to typemin(Int)
println(2^63)                # also wraps: 2^63 doesn't fit in an Int64
println(2^64)                # 0
println(10^19)               # a plausible-looking wrong answer
println(Int8(100) + Int8(100))
```

This is a deliberate trade-off: checking every addition for overflow would make integer arithmetic several times slower, and in practice 64-bit integers rarely overflow. When they might (factorials, combinatorics, products of large values), use one of three remedies:

```julia
println(Base.checked_add(1, 2))              # checked arithmetic: throws on overflow
println(factorial(20))                       # the largest factorial that fits in an Int64
println(factorial(big(30)))                  # BigInt: arbitrary precision
println(big(2)^200)
println(typeof(big(2)^200))
println(Int128(2)^100)                       # a wider fixed-size type
x = big(10)^30 + 1
println(x, " has ", ndigits(x), " digits")
```

```julia error
println(factorial(21))      # factorial checks for overflow itself
```

```julia error
println(Base.checked_mul(10^18, 10))
```

`BigInt` arithmetic allocates memory and is far slower than `Int`, so use it only where the size is genuinely unbounded. A common idiom is to start a computation with `big(…)`: every operation that touches a `BigInt` produces a `BigInt`.

### Integer division

Julia separates true division from integer division:

| Expression | Meaning | `7, 2` | `-7, 2` |
|---|---|---|---|
| `a / b` | floating-point division | `3.5` | `-3.5` |
| `div(a, b)` or `a ÷ b` | quotient, rounded toward zero | `3` | `-3` |
| `fld(a, b)` | quotient, rounded down (**fl**oor) | `3` | `-4` |
| `cld(a, b)` | quotient, rounded up (**c**ei**l**) | `4` | `-3` |
| `rem(a, b)` or `a % b` | remainder matching `div` (sign of `a`) | `1` | `-1` |
| `mod(a, b)` | remainder matching `fld` (sign of `b`) | `1` | `1` |

```julia
for (a, b) in ((7, 2), (-7, 2), (7, -2))
    println("a=$a b=$b:  ÷ $(a ÷ b)  fld $(fld(a, b))  cld $(cld(a, b))  % $(a % b)  mod $(mod(a, b))  divrem $(divrem(a, b))")
end
println(mod(-1, 24))      # hours: one hour before midnight is 23
println(mod1(12, 12))     # mod1 returns 1…n instead of 0…n-1: handy with 1-based indices
```

`mod` is the one you want for anything periodic (hours, angles, periodic boundary conditions in a simulation): `mod(-1, 24)` is 23, while `-1 % 24` is -1. `mod1(i, n)` maps any integer into `1:n`, the natural range for 1-based array indices.

:::quiz multi
Which of these expressions evaluate to `-4`? (Select all that apply.)
- [x] `fld(-7, 2)`
- [ ] `div(-7, 2)`
- [ ] `-7 ÷ 2`
- [x] `-8 ÷ 2`
- [ ] `cld(-7, 2)`
> `fld` rounds the quotient −3.5 **down** to −4. `div` and `÷` round **toward zero**, giving −3, and `cld` rounds up, also −3. `-8 ÷ 2` is exactly −4, so no rounding happens at all.
:::

## 2.3 Floating-point numbers

`Float64` (the type of `1.0`, `3.14`, `1e-9`) is the IEEE 754 double-precision format: 1 sign bit, 11 exponent bits and 52 fraction bits, about **16 significant decimal digits**, and a range from about 10⁻³⁰⁸ to 10³⁰⁸. `Float32` (literals `1.0f0`) has about 7 digits and is used where memory bandwidth matters (GPUs, machine learning); `Float16` has about 3.

A float stores a binary fraction times a power of two. Most decimal fractions, including 0.1, have no finite binary expansion, so they are **rounded** to the nearest representable value. Type a value into the widget and look at the stored bits and the exact value stored:

:::widget floatbits value=0.1
:::

```julia
println(0.1 + 0.2)
println(0.1 + 0.2 == 0.3)
println(big(0.1))                 # the exact value of the Float64 nearest to 0.1
function add_tenths(n)
    s = 0.0
    for i in 1:n
        s += 0.1
    end
    return s
end
println(add_tenths(10), "  ", add_tenths(10) == 1.0)
println(eps(1.0))                 # the gap between 1.0 and the next Float64
println(nextfloat(1.0))
println(eps(1e16))                # the gap grows with the magnitude
println(2.0^53 + 1 == 2.0^53)     # beyond 2^53, not every integer is representable
println(Float32(1/3), "  ", 1/3)
```

**Machine epsilon** `eps(1.0) ≈ 2.2 × 10⁻¹⁶` is the relative precision of `Float64`: every arithmetic operation is correctly rounded, so its result has a relative error of at most `eps/2`. Errors accumulate over many operations, which is why adding 0.1 ten times doesn't give exactly 1.0.

### Comparing floats

Because of rounding, **never test computed floats for exact equality**. Compare with a tolerance instead, using `isapprox` or its operator form `≈` (typed `\approx<Tab>`):

```julia
a = 0.1 + 0.2
println(a ≈ 0.3)                              # default: relative tolerance √eps ≈ 1.5e-8
println(isapprox(a, 0.3; rtol=1e-12))
println(1e-20 ≈ 0.0)                          # false! a relative tolerance is useless near zero
println(isapprox(1e-20, 0.0; atol=1e-12))     # near zero, give an absolute tolerance
println(abs(a - 0.3) < 1e-12)                 # the explicit form
```

The default relative tolerance means "agree in about the first half of the digits". Near zero a relative tolerance can never be satisfied (no nonzero number is relatively close to 0), so supply `atol` when the expected answer may be zero. (The `;` in `isapprox(a, b; rtol=…)` separates **keyword arguments**, Module 3.)

### Special values: Inf, NaN and signed zero

IEEE arithmetic never traps by default: overflow produces **infinity**, and undefined operations produce **NaN** ("not a number"), which then propagates through every later operation.

```julia
println(1 / 0, "  ", -1 / 0, "  ", 0 / 0)
println(floatmax(Float64) * 2)
println(Inf - Inf, "  ", 0 * Inf, "  ", sqrt(Inf))
x = NaN
println(x == x)                        # NaN is not equal to anything, even itself
println(isnan(x), "  ", isequal(x, x))
println(isfinite(1e308 * 10))
println(0.0 == -0.0, "  ", 1 / 0.0, "  ", 1 / -0.0)   # signed zero
println(nextfloat(0.0))                # the smallest positive Float64 (a subnormal)
println(floatmin(Float64))             # the smallest normal one
```

Integer division by zero, in contrast, is an error, because integers have no infinity:

```julia error
println(1 ÷ 0)
```

:::quiz multi
Which statements are true for `Float64` arithmetic? (Select all that apply.)
- [x] `NaN == NaN` is `false`
- [x] `1 / 0` is `Inf`, not an error
- [ ] `0.1 + 0.2 == 0.3` is `true` because Julia rounds the result to 16 digits
- [x] `2.0^53 + 1 == 2.0^53` is `true`
- [ ] `eps(1e16)` is the same as `eps(1.0)`
> NaN compares unequal to everything, including itself (use `isnan`). Floating-point division by zero gives ±Inf (integer division by zero throws). 0.1, 0.2 and 0.3 are each rounded to binary, and the rounded sum differs from the rounded 0.3 in the last bit. 2⁵³ + 1 needs 54 significant bits, so it rounds back to 2⁵³. The spacing of floats grows with their magnitude: `eps(1e16)` is 2.0.
:::

### Cancellation

The most damaging floating-point effect in practice is **catastrophic cancellation**: subtracting two nearly equal numbers cancels their leading digits, and the result is made only of their rounding errors.

```julia
x = 1e-8
naive  = (1 - cos(x)) / x^2           # mathematically ≈ 1/2 for small x
stable = 2 * sin(x / 2)^2 / x^2       # the same quantity, using 1 - cos x = 2 sin²(x/2)
println("naive  = ", naive)
println("stable = ", stable)
println(cos(x) == 1.0)
println(expm1(1e-10), "  ", exp(1e-10) - 1)   # library functions for exactly this problem
println(log1p(1e-10), "  ", log(1 + 1e-10))
```

`cos(1e-8)` is 1 − 5 × 10⁻¹⁷, which rounds to exactly `1.0`, so the naive formula returns 0 instead of 0.5: *every* digit is wrong. The cure is algebra: rewrite the formula so that it doesn't subtract nearly equal quantities. Standard libraries provide `expm1(x) = eˣ − 1` and `log1p(x) = log(1 + x)` for exactly this reason. Module 20 returns to numerical stability.

### Arbitrary precision: BigFloat

`BigFloat` gives floating point with as many bits as you ask for (256 by default, about 77 digits). It is useful for checking the accuracy of a `Float64` computation, and for constants. Note the difference between `big"0.1"`, which parses the *decimal* number at `BigFloat` precision, and `big(0.1)`, which converts the `Float64` value 0.1, already rounded to 53 bits:

```julia
println(big(π))
println(sqrt(big(2)))
setprecision(BigFloat, 1000) do       # 1000 bits ≈ 301 decimal digits, inside this block only
    println(string(exp(big(1)))[1:60], "…")
end
println(big"0.1")                      # the decimal 0.1 rounded to 256 bits
println(big(0.1))                      # the Float64 0.1 converted exactly: already wrong after 17 digits
println(big"0.1" == big(0.1))
```

## 2.4 Rationals, complex numbers and constants

**Rationals** are exact fractions, written with `//`. They are always kept in lowest terms with a positive denominator:

```julia
r = 3 // 4 + 1 // 6
println(r, "  ", numerator(r), "/", denominator(r))
println(6 // 8, "  ", 1 // -2)        # normalised
println(float(r), "  ", r * 12)
h = sum(1 // k for k in 1:10)          # the 10th harmonic number, exactly
println(h, " ≈ ", float(h))
```

**Complex numbers** use `im` for the imaginary unit:

```julia
z = 3 + 4im
println(z, "  ", typeof(z))
println(abs(z), "  ", angle(z), "  ", conj(z))
println(real(z), "  ", imag(z))
println((1 + 2im) * (3 - im))
println(sqrt(-1 + 0im), "  ", sqrt(complex(-4)))
println(exp(im * π))                   # Euler: -1, up to rounding in the imaginary part
println(cis(π / 3))                    # cis(θ) = cos θ + i sin θ
```

`sqrt(-1.0)` throws a `DomainError` instead of returning a complex number: a function's return *type* depends only on its argument *types*, not on their values (this is what makes Julia's compiler effective, Module 14). Pass a complex argument to get a complex answer.

**Irrational constants** such as `π` (or `pi`) and `ℯ` (Euler's number, `\euler<Tab>`) are special values that convert to whatever precision the surrounding arithmetic needs:

```julia
println(π)
println(typeof(π))
println(Float32(π), "  ", Float64(π))
println(big(π))
println(Float64(ℯ), "  ", exp(1))
println(2π)                            # Float64 arithmetic: π converts to Float64 here
```

## 2.5 The numeric type tree

Julia's types form a tree. The concrete number types (the ones values actually have) are leaves; above them are **abstract types** that group related types:

:::flow Part of Julia's numeric type hierarchy (abstract types in the middle, concrete types at the leaves)
Number -> Real -> Integer -> Signed -> Int8 · Int16 · Int32 · Int64 · Int128 · BigInt
Integer -> Unsigned -> UInt8 · UInt16 · UInt32 · UInt64 · UInt128
Integer -> Bool
Real -> AbstractFloat -> Float16 · Float32 · Float64 · BigFloat
Real -> Rational · AbstractIrrational
Number -> Complex
:::

```julia
using InteractiveUtils               # supertypes, subtypes (loaded automatically in the REPL)
println(supertypes(Float64))
println(subtypes(Integer))
println(Float64 <: Real, "  ", Int <: AbstractFloat)   # <: means "is a subtype of"
println(3 isa Integer, "  ", 3.0 isa Integer)          # isa tests a value
println(isconcretetype(Float64), "  ", isconcretetype(Real))
```

Abstract types exist so that you can write one function for a whole family: a function declared for `x::Real` accepts integers, floats and rationals alike. Module 8 covers the type system in depth; for now, the important distinction is between **concrete types** (every value has exactly one) and **abstract types** (groupings, never the type of a value).

## 2.6 Conversion, rounding and promotion

**Conversion** turns a value into another type. Calling a type like a function converts, and it refuses to lose information silently:

```julia
println(Float64(3), "  ", Int(3.0), "  ", Int8(100))
println(convert(Float64, 7), "  ", UInt8(255))
println(round(Int, 2.7), "  ", trunc(Int, -2.7), "  ", floor(Int, -2.7), "  ", ceil(Int, -2.2))
println(round(2.5), "  ", round(3.5), "  ", round(-2.5))      # ties go to the even neighbour
println(round(3.14159; digits=2), "  ", round(1234.5; sigdigits=2))
println(parse(Int, "42") + 1, "  ", parse(Float64, "6.02e23"))
println(string(42) * "!", "  ", string(3.0))
println(Int('A'), "  ", Char(97))
```

```julia error
println(Int(3.5))           # 3.5 is not an integer: no silent truncation
```

```julia error
println(Int8(200))          # 200 doesn't fit in an Int8
```

The rounding functions make you say *how* to round: `round` (to nearest, ties to even, the IEEE default that avoids a systematic bias), `trunc` (toward zero), `floor` (down) and `ceil` (up). Giving the target type as the first argument, `round(Int, x)`, returns an integer; without it you get a float such as `3.0`.

### Promotion in mixed arithmetic

When an operation mixes types, Julia **promotes** the arguments to a common type that can represent both, then does the operation in that type:

```julia
println(1 + 2.5, "  ", typeof(1 + 2.5))
println(1 + 1//2, "  ", typeof(1 + 1//2))
println(1//2 + 0.5, "  ", typeof(1//2 + 0.5))
println(2 + 3im + 0.5, "  ", typeof(2 + 3im + 0.5))
println(typeof(1.0f0 + 1), "  ", typeof(1.0f0 + 1.0))
println(typeof(Int8(1) + Int8(1)), "  ", typeof(Int8(1) + 1))
println(promote(1, 2.5), "  ", promote_type(Int, Float32))
```

Note that `Float32 + Int` stays `Float32` (promoting a float to a wider float just because an integer appeared would silently double memory use), and that `Int8 + Int8` stays `Int8` (and can overflow at 127). Promotion is not built into the compiler: it is defined by ordinary Julia rules (`promote_rule`) that your own types can extend, which is how a user-defined number type can mix with built-in ones (Module 9).

## 2.7 Equality, constants and names

Julia has three notions of "equal":

| Operator | Question | `1 == 1.0` | `NaN`, `NaN` | `0.0`, `-0.0` |
|---|---|---|---|---|
| `==` | numerically equal? | `true` | `false` | `true` |
| `isequal` | equal as dictionary keys? | `true` | `true` | `false` |
| `===` | identical (same type and bits, or same object)? | `false` | `true` | `false` |

```julia
println(1 == 1.0, "  ", 1 === 1.0, "  ", isequal(1, 1.0))
println(NaN == NaN, "  ", isequal(NaN, NaN), "  ", NaN === NaN)
println(0.0 == -0.0, "  ", isequal(0.0, -0.0))
println(1 < 2 <= 2 < 3)             # comparisons chain, as in mathematics
println(1 != 2, "  ", 1 ≠ 2)        # ≠ is \ne<Tab>
```

**Constants** declared with `const` are global names that will never be rebound. They matter for performance: code that uses a non-constant global can't assume its type (Module 15), while a `const` behaves like a literal.

```julia
const G = 6.674_30e-11       # gravitational constant, m³ kg⁻¹ s⁻²
const M_EARTH = 5.972e24     # kg
const R_EARTH = 6.371e6      # m
g = G * M_EARTH / R_EARTH^2
println("g at the surface ≈ ", round(g; digits=3), " m/s²")
```

**Naming conventions** in Julia code, which the standard library and almost every package follow:

- variables and functions: `lowercase` or `snake_case` (`total_mass`, `isapprox`); types and modules: `CamelCase` (`Float64`, `LinearAlgebra`);
- functions that **modify** their arguments end in `!` (`push!`, `sort!`): a warning to the reader, not a language rule;
- constants: either style, often `UPPER_CASE` for physical constants;
- Unicode names for mathematical quantities (`α`, `Δt`, `ψ₀`) are welcome in mathematical code; keep plain ASCII names for anything other people will need to type often.

## Exercises

:::exercise Checked factorials and digit sums
Write two functions:

- `checked_factorial(n)` returns n! as an `Int` for `0 <= n`, computed with `Base.checked_mul` so that it **throws** an `OverflowError` instead of silently wrapping when the result doesn't fit (it does for `n >= 21`). Don't use the built-in `factorial`.
- `digit_sum_factorial(n)` returns the sum of the decimal digits of n! for any `n >= 0`, however large; use `BigInt`. (The function `digits(x)` returns the decimal digits of an integer as an array, least significant first, and `sum` adds them up.)

```julia starter
function checked_factorial(n)
    p = 1
    for k in 2:n
        p = p * k
    end
    return p
end

digit_sum_factorial(n) = 0
```

```julia solution
function checked_factorial(n)
    n >= 0 || throw(DomainError(n, "factorial of a negative number"))
    p = 1
    for k in 2:n
        p = Base.checked_mul(p, k)
    end
    return p
end

digit_sum_factorial(n) = sum(digits(factorial(big(n))))
```

```julia tests
@check_eq checked_factorial(0) 1
@check_eq checked_factorial(5) 120
@check_eq checked_factorial(20) 2432902008176640000
@check checked_factorial(20) isa Int
@check_throws OverflowError checked_factorial(21)
@check_throws OverflowError checked_factorial(25)
@check_eq digit_sum_factorial(10) 27
@check_eq digit_sum_factorial(100) 648
@check_eq digit_sum_factorial(0) 1
check_done()
```

**Line by line.** The starter computes `21!` as `-4249290049419214848`: the product wrapped around, and nothing complained. `Base.checked_mul(p, k)` performs the same multiplication but checks the processor's overflow flag and throws an `OverflowError` when it is set; the cost is one extra, well-predicted branch per multiplication. The guard `n >= 0 || throw(…)` uses short-circuit `||` (Module 3): the `throw` runs only if the condition is false. For the digit sum, `big(n)` makes the argument a `BigInt`, so `factorial` uses its arbitrary-precision method; `digits` splits the result into decimal digits and `sum` adds them. 100! has 158 digits, summing to 648 (a classic Project Euler problem).
:::

:::exercise Numerically stable formulas
The functions below are mathematically correct but lose all their accuracy for small `x`. Rewrite each one so that it is accurate (relative error below 10⁻¹²) for all `x` with `1e-12 <= abs(x) <= 1`:

- `one_minus_cos(x)` computes 1 − cos x. Use the identity 1 − cos x = 2 sin²(x/2).
- `sqrt_diff(x)` computes √(1 + x) − 1. Multiply and divide by the conjugate √(1 + x) + 1.
- `rel_error(approx, exact)` returns `abs(approx - exact) / abs(exact)` (it is already correct; it is used by the tests).

```julia starter
one_minus_cos(x) = 1 - cos(x)
sqrt_diff(x) = sqrt(1 + x) - 1
rel_error(approx, exact) = abs(approx - exact) / abs(exact)
```

```julia solution
one_minus_cos(x) = 2 * sin(x / 2)^2
sqrt_diff(x) = x / (sqrt(1 + x) + 1)
rel_error(approx, exact) = abs(approx - exact) / abs(exact)
```

```julia tests
@check rel_error(one_minus_cos(1.0), big(1) - cos(big(1))) < 1e-12
@check rel_error(one_minus_cos(1e-3), big(1) - cos(big(1e-3))) < 1e-12
@check rel_error(one_minus_cos(1e-8), big(1) - cos(big(1e-8))) < 1e-12
@check rel_error(one_minus_cos(-2e-6), big(1) - cos(big(-2e-6))) < 1e-12
@check rel_error(sqrt_diff(0.5), sqrt(big(1.5)) - 1) < 1e-12
@check rel_error(sqrt_diff(1e-9), sqrt(1 + big(1e-9)) - 1) < 1e-12
@check rel_error(sqrt_diff(-1e-12), sqrt(1 + big(-1e-12)) - 1) < 1e-12
@check one_minus_cos(1e-8) > 0
check_done()
```

**Line by line.** For tiny `x`, `cos(x)` and `sqrt(1 + x)` are within one rounding error of 1, so subtracting 1 leaves only rounding noise: `1 - cos(1e-8)` is exactly 0 in `Float64`. The rewritten forms contain **no subtraction of nearly equal numbers**: `sin(x/2)` is accurate for small arguments, and in `x / (sqrt(1 + x) + 1)` the denominator adds two positive numbers near 1, which is harmless. The tests compute the exact answer in `BigFloat` (`big(1e-8)` converts the `Float64` input exactly) and require a relative error below 10⁻¹², a good way to test any numerical routine. (The standard library already solves the second problem for you in a related form: `sqrt(1 + x) - 1` equals `expm1(log1p(x) / 2)`.)
:::

## Challenge questions

**1.** Julia's integer arithmetic wraps around on overflow while Python's integers grow without limit. Why did Julia make this choice, and why is it rarely a problem in practice?

:::answer Answer
Speed and predictability of types. If `Int + Int` could return either an `Int` or a `BigInt` depending on the values, the compiler could no longer know the result type of an integer addition, every integer operation would need an overflow check and a possible allocation, and loops over integers would be many times slower (this is exactly why Python integer arithmetic is slow). With 64-bit integers, values up to 9.2 × 10¹⁸ fit, which covers indices, counters and almost all integer quantities in practice; computations that genuinely grow without bound (factorials, combinatorics, exact number theory) are rare and easy to spot, and you opt in to `BigInt` or checked arithmetic there.
:::

**2.** A loop `x = 0.0; while x != 1.0; x += 0.1; end` never terminates. Why? Write a correct version.

:::answer Answer
After ten additions `x` is 0.9999999999999999, not 1.0, and the next addition gives 1.0999999999999999, so `x` steps over 1.0 and the condition `x != 1.0` stays true forever. Never use exact equality to end a floating-point loop. Use an integer counter and compute the float from it: `for k in 0:10; x = k / 10; …; end` (each value is then correctly rounded, with no accumulated error), or a range `for x in 0:0.1:1`, which Julia constructs carefully so that it hits the endpoint exactly, or at least test `x < 1.0 - 0.05` instead of `!=`.
:::

**3.** Why is `round(2.5)` equal to `2.0` and not `3.0`?

:::answer Answer
The IEEE 754 default rounding rule is *round half to even* ("banker's rounding"): a value exactly halfway between two integers rounds to the even one. Always rounding halves up introduces a systematic upward bias: in a long sum of rounded values the errors accumulate in one direction, while ties-to-even rounds up as often as down on average. If you need another rule, Julia lets you say so: `round(2.5, RoundNearestTiesAway)` gives 3.0, and `RoundUp`, `RoundDown`, `RoundToZero` are also available.
:::

**4.** For which values does `x == x` fail, and for which does `x === y` differ from `x == y` for floats? Why does `Dict` use `isequal` rather than `==`?

:::answer Answer
`x == x` is false only for NaN. `===` compares bit patterns, so it differs from `==` for NaN (`NaN === NaN` is true, `==` false; note that different NaN bit patterns are not `===`) and for signed zeros (`0.0 == -0.0` but not `===`). A dictionary needs equality to be an *equivalence relation* consistent with hashing: if keys could be unequal to themselves, a NaN key could be inserted but never found again. `isequal` treats all NaNs as equal to each other and distinguishes -0.0 from 0.0, and `hash` is defined to agree with it.
:::

## Module project: a floating-point laboratory

**Goal.** A program that explores the floating-point types experimentally, without trusting the built-in constants, and then compares with them:

1. For `Float16`, `Float32`, `Float64` and `BigFloat`, find **machine epsilon** by halving: start at `e = one(T)` and halve it while `one(T) + e/2 > one(T)`. Compare with `eps(T)`, and report the number of significant decimal digits, `-log10(eps)`.
2. Find the **largest finite value** by doubling from 1 until the next doubling overflows to `Inf`, then compare with `floatmax(T)`.
3. Find the **smallest positive value** by halving until the next halving gives 0 (this reaches the subnormal numbers), and compare with `nextfloat(zero(T))`.
4. The harmonic series 1 + 1/2 + 1/3 + … diverges, but in floating point it "converges": once 1/n is smaller than half the spacing of floats around the partial sum, adding it changes nothing. In `Float32`, find the `n` at which the sum stops changing and the value it stops at. Then do the same sum with **Kahan compensated summation** and up to the same `n`, and compare both with the `Float64` sum.
5. Estimate how long the `Float64` series would take to stall at 10⁹ terms per second.

:::answer Full solution with line-by-line explanation
```julia
using Printf

function epsilon_by_halving(::Type{T}) where {T}
    e = one(T)
    while one(T) + e / 2 > one(T)
        e /= 2
    end
    return e
end

function largest_by_doubling(::Type{T}) where {T}
    x = one(T)
    while isfinite(2x)
        x *= 2
    end
    # x is the largest power of two; fill in the fraction bits from the top
    step = x / 2
    while step >= eps(x) && isfinite(x + step)
        x += step
        step /= 2
    end
    return x
end

function smallest_by_halving(::Type{T}) where {T}
    x = one(T)
    while x / 2 > zero(T)
        x /= 2
    end
    return x
end

println("Machine constants, found experimentally (✓ = agrees with the built-in value)")
for T in (Float16, Float32, Float64)
    e = epsilon_by_halving(T)
    M = largest_by_doubling(T)
    m = smallest_by_halving(T)
    @printf("%-8s eps = %-11.4g %s  digits ≈ %5.2f   max = %-11.5g %s   min = %-11.4g %s\n",
            T, e, e == eps(T) ? "✓" : "✗", -log10(e), M, M == floatmax(T) ? "✓" : "✗",
            m, m == nextfloat(zero(T)) ? "✓" : "✗")
end
eb = epsilon_by_halving(BigFloat)
@printf("BigFloat eps = %.4g  (%d bits, ≈ %.1f digits)  %s\n", eb, precision(BigFloat),
        -log10(eb), eb == eps(BigFloat) ? "✓" : "✗")

# ---- the harmonic series in Float32 ----
function harmonic_stall(::Type{T}) where {T}
    s = zero(T)
    n = 0
    while true
        n += 1
        t = s + one(T) / T(n)
        t == s && return n, s      # adding 1/n no longer changes the sum
        s = t
    end
end

function kahan_harmonic(::Type{T}, N) where {T}
    s = zero(T)
    c = zero(T)                    # running compensation: the low-order bits lost so far
    for n in 1:N
        y = one(T) / T(n) - c
        t = s + y
        c = (t - s) - y            # what was lost when adding y
        s = t
    end
    return s
end

function plain_harmonic(::Type{T}, N) where {T}
    s = zero(T)
    for n in 1:N
        s += one(T) / T(n)
    end
    return s
end

n, s32 = harmonic_stall(Float32)
println()
println("Float32 harmonic series stops changing at n = $n, with sum = $s32")
k32 = kahan_harmonic(Float32, n)
s64 = plain_harmonic(Float64, n)
@printf("same %d terms:  Float32 plain %.7f   Float32 Kahan %.7f   Float64 %.7f\n", n, s32, k32, s64)
@printf("errors vs Float64:  plain %.2e   Kahan %.2e\n", abs(s32 - s64), abs(k32 - s64))

# ---- when would Float64 stall? ----
# The sum stalls when 1/n < eps(s)/2, and s ≈ ln(n) + γ.  Solve n·eps(ln n + γ)/2 > 1 by doubling n.
function float64_stall_estimate()
    γ = Base.MathConstants.eulergamma
    N = 1.0
    while N * eps(log(N) + γ) / 2 < 1
        N *= 2
    end
    return N, log(N) + γ
end
N, S = float64_stall_estimate()
days = N / 1e9 / 86400
@printf("\nFloat64 would stall after about %.1e terms (sum ≈ %.1f): %.1f days at 10⁹ terms/s\n",
        N, S, days)
```

**Generic code.** Each function takes the floating-point type itself as an argument, written `::Type{T}` with a type parameter `where {T}` (Module 8), and uses `one(T)`, `zero(T)` and `T(n)` to build values of that type. The *same* source code is therefore compiled separately for `Float16`, `Float32`, `Float64` and `BigFloat`, each version using that type's arithmetic: this is the specialisation of Module 1 at work, and it is how Julia libraries support any number type without duplicating code.

**Epsilon by halving.** The loop keeps halving `e` while adding *half* of it to 1 still changes 1; it stops at the smallest power of two that does, which is exactly `eps(T)`. The digits column shows the familiar figures of about 3, 7 and 16 significant decimal digits.

**Largest finite value.** Doubling finds the largest power of two below the overflow threshold; the second loop then adds the halves of that power, one bit at a time from the most significant fraction bit down, as long as the result stays finite, which fills in all the fraction bits of `floatmax`.

**Smallest positive value.** Halving continues below `floatmin` (the smallest *normal* number) into the **subnormal** range, where precision is gradually lost, down to `nextfloat(0)`, which has a single significant bit: 6.0e-8 for Float16, 1.4e-45 for Float32, 4.9e-324 for Float64.

**The harmonic series.** `harmonic_stall` adds terms until `s + 1/n == s`; in `Float32` that happens after about two million terms, at a sum a little above 15.4. The true sum of that many terms is about 15.13, so the plain `Float32` sum has an absolute error of about 0.27 (it overshoots because once `s` exceeds 8, every 1/n is rounded to a multiple of the coarse spacing of floats near `s`, and these roundings were biased upward). **Kahan summation** keeps a correction `c` holding the low-order bits lost in each addition and feeds them back into the next term; with the same `Float32` arithmetic it gets the sum right to about one unit in the last place. It costs four operations per term instead of one; Julia's built-in `sum` uses *pairwise* summation, which gets most of the same benefit almost for free.

**Float64.** The last part solves for the stall point instead of running the loop: in `Float64` it is around 10¹⁴–10¹⁵ terms, which at 10⁹ additions per second takes days to weeks of computation. A "converging" divergent series is the most famous symptom of finite precision, and the reason serious summation code cares about accumulated rounding error.
:::
