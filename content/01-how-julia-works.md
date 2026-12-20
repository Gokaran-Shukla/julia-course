---
title: How Julia Works
part: Part I · Foundations
focus: ★★★ Core
time: 8 h
summary: What Julia is, who uses it and why it was created (the two-language problem); a short history from 2009 to Julia 1.11; your first programs with println, variables and string interpolation; the REPL and its modes; how Julia runs code (parsing, lowering, type inference, specialisation, LLVM and native code) and why the first call of a function is slow; looking at each stage with @code_lowered, @code_typed and @code_llvm; reading error messages; scripts, command-line arguments and standard input. Project: a reverse-Polish-notation calculator that reads commands from standard input.
---

**Julia** is a programming language for technical computing that is as pleasant to write as Python or MATLAB and runs as fast as C or Fortran. You can type `x = rand(1000)` into an interactive prompt and look at the result, and you can also write the inner loop of a climate model, a molecular-dynamics code or a differential-equation solver in the same language, with no rewrite in a "fast" language.

That combination is the reason Julia exists. Its creators (Jeff Bezanson, Stefan Karpinski, Viral Shah and Alan Edelman) called the problem it solves the **two-language problem**: scientists prototype in a convenient, slow language (Python, R, MATLAB) and then rewrite the performance-critical parts in a fast, inconvenient one (C, C++, Fortran), so every project is maintained twice and the people who understand the science often can't read the fast code. Julia's answer is a **dynamic language with a just-in-time compiler designed around a type system**: code looks dynamic, but each function is compiled to native machine code specialised for the exact types it is called with.

Julia is used for climate modelling (CliMA, the Climate Modelling Alliance at Caltech and MIT), pharmacometrics (Pumas, used in drug approvals), astronomy (the Celeste project catalogued 188 million astronomical objects on a supercomputer), economics (the Federal Reserve Bank of New York's DSGE model), aerospace, power-systems optimisation, quantum many-body physics (ITensors.jl), materials science (DFTK.jl, a density-functional-theory code) and machine learning (Flux.jl, Lux.jl). The package **DifferentialEquations.jl** is widely regarded as the most complete differential-equation suite in any language.

## 1.1 A short history

| Version | Year | What it brought |
|---|---|---|
| — | 2009 | work starts at MIT |
| 0.1 | 2012 | first public release; the blog post *Why We Created Julia* |
| **1.0** | 2018 | **stability guarantee**: code written for 1.0 keeps working in every 1.x |
| 1.5 | 2020 | multithreading becomes stable and mainstream |
| 1.6 | 2021 | parallel precompilation, much faster package loading; long-term support (LTS) |
| 1.9 | 2023 | **native code caching** for packages: the "time to first plot" problem largely solved |
| **1.10** | 2023 | current **long-term-support** release; new parser with much better syntax-error messages |
| **1.11** | 2024 | the `Memory` type underlying arrays, `public` keyword, faster startup; *used in this course* |
| 1.12 | 2025 | experimental `--trim` for small standalone executables, redefinable structs |

Julia 1.x is **stable**: code written for 1.0 still runs on 1.11. The language evolves by adding things, not by breaking them, which is one reason the package ecosystem (more than 10 000 registered packages) composes so well.

## 1.2 Your first program

Press **▶ Run**. The code is sent to a real Julia 1.11 on Compiler Explorer and the output appears below it.

```julia
println("Hello, world!")
println("1 + 2 = ", 1 + 2)
print("print does not add a newline, ")
print("so these two calls share a line\n")
```

`println` prints its arguments one after the other and then a newline; `print` doesn't add the newline. Arguments can be any values: numbers are converted to text automatically.

### Variables

A **variable** is a name for a value. Assignment uses `=`, and there are no declarations: the name is created by the first assignment.

```julia
radius = 2.5
area = π * radius^2          # π is a built-in constant; type it as \pi<Tab> in the REPL
println("area = ", area)

name = "Ada"
age = 36
println("$name is $age years old")             # string interpolation with $
println("next year she will be $(age + 1)")   # $( … ) interpolates any expression
```

- `^` is exponentiation, so `radius^2` is radius squared.
- Inside a string, `$name` inserts the value of `name`, and `$( … )` inserts the value of any expression. This **interpolation** is how most Julia programs build text.
- Julia source code is **Unicode**: `π`, `θ`, `ω₀`, `Δx` and `∑` are valid names, typed in the REPL and in editors as `\pi`, `\theta`, `\omega\_0`, `\Delta` followed by Tab. Physics formulas can look like physics.
- A `#` starts a comment that runs to the end of the line; `#= … =#` is a multi-line comment.

```julia
θ = π / 6
ω₀ = 2π * 50          # a number directly before a name means multiplication: 2π == 2 * π
Δt = 1e-3
println("sin(θ) = ", sin(θ))
println("ω₀ Δt = ", ω₀ * Δt)
#= A multi-line comment
   can span several lines. =#
```

Writing `2π` or `3x` means multiplication (**numeric-literal coefficients**), which makes formulas read naturally: `2x^2 + 3x + 1`.

:::quiz single
What does `x = 3; println("x² is $x^2")` print?
- [ ] `x² is 9`
- [x] `x² is 3^2`
- [ ] `x² is $x^2`
- [ ] an error, because `²` is not allowed in a string
> `$x` interpolates only the name `x`; the `^2` that follows is ordinary text. To interpolate the result of an expression, wrap it in parentheses: `"x² is $(x^2)"` prints `x² is 9`. Any Unicode character, including `²`, can appear in a string.
:::

## 1.3 The REPL

Most Julia work starts in the **REPL** (read–eval–print loop), the prompt you get by running `julia` in a terminal. You type an expression, and Julia evaluates it and prints its value:

```jlcon
julia> 1 + 2
3

julia> x = [1, 2, 3];          # a trailing semicolon suppresses the printed value

julia> sum(x) / length(x)
2.0

julia> ans * 10                # ans is the last value
20.0
```

The REPL has **modes**, entered by typing one character at the start of an empty line, and left with Backspace:

| Key | Mode | Prompt | Use |
|---|---|---|---|
| `?` | help | `help?>` | documentation of any function, e.g. `?sum` |
| `]` | package | `pkg>` | install and manage packages, e.g. `add Plots` |
| `;` | shell | `shell>` | run a shell command, e.g. `ls` |

```jlcon
help?> println
search: println printstyled print sprint isprint

  println([io::IO], xs...)

  Print (using print) xs to io followed by a newline. If io is not supplied, prints to the default
  output stream stdout.
```

Other habits worth forming from day one:

- **Tab completion** works for names, file paths, and LaTeX-like symbols (`\alpha<Tab>` → `α`).
- `@doc sum` or `?sum` shows documentation; `methods(sum)` lists every method of a function; `apropos("eigen")` searches documentation text.
- The package **Revise.jl** reloads your code automatically when you edit a file, so a REPL session can last all day. Almost every Julia developer loads it at startup.

In this course each run starts a fresh Julia process, so there is no REPL; the examples are **scripts**, exactly as if you saved them in a file `main.jl` and ran `julia main.jl`.

## 1.4 How Julia runs your code

When you call a function, Julia doesn't interpret it line by line. It **compiles** it to machine code first, the first time it is called with a particular combination of argument types:

:::flow How a Julia function becomes machine code (on its first call with given argument types)
source text -> [parser] -> expression tree (Expr) -> [lowering] -> lowered code
lowered code -> [type inference, for these argument types] -> typed code -> [LLVM] -> native machine code
:::

1. The **parser** turns the text into an **expression tree** (Julia's own data structure `Expr`; Module 17 shows how macros manipulate it).
2. **Lowering** rewrites it into a simpler form: loops become `goto`s, `x += 1` becomes `x = x + 1`.
3. **Type inference** works out the type of every variable and every intermediate value, *given the types of the arguments*. This is the step that makes Julia fast.
4. The typed code is handed to **LLVM** (the compiler infrastructure also behind Clang and Rust), which optimises it and produces **native machine code** for your processor.
5. The result is cached. The next call with the same argument types jumps straight to the machine code.

The key idea is **specialisation**: one function you write becomes many compiled versions, one per combination of argument types it is called with. `f(x) = 2x + 1` called with an `Int` produces integer machine instructions; called with a `Float64` it produces floating-point ones; each is as fast as the equivalent C.

```julia
f(x) = 2x + 1                # a one-line function definition

println(f(3))                # compiled for Int, then run
println(f(3.0))              # compiled again, for Float64
println(f(1//3))             # and again, for a Rational{Int}
println(f(2 + 3im))          # and for a Complex{Int}
```

### Seeing the stages

Julia lets you look at every stage with macros (names starting with `@`, Module 17). For the tiny function `f`:

```julia
using InteractiveUtils       # @code_… macros; loaded automatically in the REPL

f(x) = 2x + 1
display(@code_lowered f(3))
println("---- typed, for an Int argument ----")
display(@code_typed f(3))
println("---- typed, for a Float64 argument ----")
display(@code_typed f(3.0))
```

The typed code for `Int` uses `Base.mul_int` and `Base.add_int`, single machine instructions, and the return type is known to be `Int64`; for `Float64` it is `mul_float` and `add_float`. Going one level further:

```julia
using InteractiveUtils
f(x) = 2x + 1
@code_llvm debuginfo=:none f(3)
```

The LLVM code multiplies by 2 with a left shift (`shl`) and then adds 1 with a bitwise `or`: after a shift the lowest bit is always 0, so or-ing in a 1 is the same as adding 1. Two instructions, exactly what a C compiler emits for `2*x + 1`. `@code_native f(3)` shows the final x86 assembly. You don't need to read these to write Julia, but when a function is slower than you expect, `@code_warntype` and `@code_llvm` are where experts look (Module 15).

:::quiz multi
Which statements about how Julia runs a function are true? (Select all that apply.)
- [x] A function is compiled the first time it is called with a given combination of argument types
- [ ] A function is compiled once, when it is defined, for all possible argument types
- [x] Calling the same function with an `Int` and then with a `Float64` produces two compiled versions
- [ ] Julia interprets each line every time it runs, which is why loops are slow
- [x] Type inference works out the types of the intermediate values from the types of the arguments
> Julia compiles **lazily and per argument types**: defining `f` compiles nothing; `f(3)` compiles a version for `Int`, and `f(3.0)` another one for `Float64`. Type inference uses the argument types to deduce all the other types in the body, which lets LLVM generate code as specific as hand-written C. Loops in Julia are compiled, not interpreted, and are fast (unlike in Python or MATLAB).
:::

### The price: compilation latency

Compilation takes time, and it happens the first time each function is called. You can see it with `@time`, which prints how long an expression took, how much memory it allocated, and how much of the time was compilation:

```julia
function harmonic(n)              # 1 + 1/2 + 1/3 + … + 1/n
    s = 0.0
    for i in 1:n
        s += 1 / i
    end
    return s
end

n = 10
@time harmonic(n)          # first call: includes compiling harmonic for an Int argument
@time harmonic(n)          # second call: just runs the machine code
n = 10_000_000
@time harmonic(n)          # ten million iterations
println(harmonic(n))
```

The first call reports a noticeable time, almost all of it "compilation time"; the second takes a few microseconds or less. Ten million loop iterations then run in well under a second (the shared server behind this page is slower than a typical laptop): the loop has been compiled to a handful of machine instructions per iteration, as in C. (`10_000_000` is just `10000000`: underscores in number literals are ignored and make big numbers readable.)

This is the **time-to-first-X** problem: interactive work pays a compilation cost the first time each function (and each package) is used. Julia 1.9+ caches compiled package code on disk, which removed most of it, and keeping a long-running REPL session (with Revise.jl) removes the rest. It is also why, throughout this course, timing examples **call a function once before measuring it**.

:::note Global code is slower
`@time` above measured *calls to a function*. Code written directly at the top level of a script (outside any function) uses **global variables**, whose types can change at any time, so Julia can't specialise it in the same way. The first performance rule of Julia is therefore: **put performance-critical code inside functions.** Module 15 shows the difference in numbers.
:::

## 1.5 Values and types

Every value in Julia has a **type**, and `typeof` tells you which. Variables don't have types of their own: a name can refer to a value of any type, and can be reassigned to a value of a different one.

```julia
println(typeof(42))          # Int64: a 64-bit integer (Int is an alias for it on 64-bit machines)
println(typeof(42.0))        # Float64: a double-precision floating-point number
println(typeof("hello"))     # String
println(typeof('h'))         # Char: a single Unicode character, in single quotes
println(typeof(true))        # Bool
println(typeof(1//3))        # Rational{Int64}: an exact fraction
println(typeof(2 + 3im))     # Complex{Int64}
println(typeof([1, 2, 3]))   # Vector{Int64}: an array of Int64
println(typeof(sin))         # typeof(sin): every function has its own type

x = 10
println(typeof(x))
x = "now a string"           # allowed: x is just a name
println(typeof(x))
```

Some arithmetic facts that surprise newcomers:

```julia
println(7 / 2)       # 3.5: / always gives a floating-point result
println(7 ÷ 2)       # 3: integer division (÷ is \div<Tab>; also div(7, 2))
println(7 % 2)       # 1: remainder (rem)
println(-7 % 2)      # -1: the remainder takes the sign of the dividend
println(mod(-7, 2))  # 1: mod takes the sign of the divisor
println(2^10)        # 1024
println(2^-1)        # 0.5
println(1 // 3 + 1 // 6)   # 1//2: exact rational arithmetic
println(sqrt(2))     # 1.4142135623730951
println(0.1 + 0.2)   # 0.30000000000000004: binary floating point (Module 2)
```

Module 2 covers the numeric types properly, including what happens when an `Int` overflows (it wraps around silently, as in C) and why `0.1 + 0.2 != 0.3`.

## 1.6 Reading error messages

Julia's errors name the exception type, explain it, and point to the line where it happened. In this course, errors are printed as `ERROR: <type>: <message>`, followed by the stack frames in your code and the line where the failing top-level expression started. Run each of these:

```julia error
println("start")
x = 10
println(y)                   # y was never defined
```

An `UndefVarError` means a name has no value: a typo, or a variable used before its first assignment. Everything up to the error ran, so "start" was printed.

```julia error
println(1 + "2")             # adding a number and a string
```

A **`MethodError`** is the most common Julia error, and the most informative. Julia looks for a *method* of `+` that accepts an `Int64` and a `String`, finds none, and says so. (Calling functions with the right method is what **multiple dispatch** is about: Module 9. To turn the string into a number, use `parse(Int, "2")`.)

```julia error
v = [10, 20, 30]
println(v[1])                # arrays are indexed from 1
println(v[4])                # there is no 4th element
```

A **`BoundsError`**: Julia checks array indices by default, so an out-of-range index is an error instead of a silent memory corruption. Note that **the first element is `v[1]`**, as in mathematics, Fortran and MATLAB (not `v[0]` as in C and Python).

```julia error
function area(r)
    return π * r^2
end
println(area(2)
```

A **`ParseError`**: the code isn't valid Julia (here a missing closing parenthesis). The parser shows the exact position. Since nothing runs until the whole expression has been parsed, nothing was printed.

```julia error
function safe_sqrt(x)
    x < 0 && throw(DomainError(x, "the argument must be non-negative"))
    return sqrt(x)
end
println(safe_sqrt(16.0))
println(safe_sqrt(-1.0))
```

Your own code can **throw** exceptions too (Module 11). The stack frames show the chain of calls: the error was thrown inside `safe_sqrt`, which was called from the top level of `main.jl`. (`cond && action` runs `action` only if `cond` is true: Module 3.)

:::quiz single
A program stops with `ERROR: MethodError: no method matching sqrt(::String)`. What is the most likely cause?
- [ ] `sqrt` is not available until a package is loaded
- [x] `sqrt` was called with a `String`, for example a number read from input that was never parsed
- [ ] the string was empty
- [ ] the result of `sqrt` was too large
> A `MethodError` means no method of the function accepts arguments of these types. `sqrt` has methods for numbers, not for text; text read from a file or from standard input is a `String` until you `parse` it: `sqrt(parse(Float64, s))`.
:::

## 1.7 Scripts, arguments and input

A Julia **script** is a text file, conventionally ending in `.jl`, run with `julia file.jl`. The command-line arguments after the file name are in the global array `ARGS`, as strings:

```julia norun
# greet.jl — run as:  julia greet.jl Ada 3
name = ARGS[1]
times = parse(Int, ARGS[2])      # ARGS holds strings: convert explicitly
for i in 1:times
    println("Hello, $name! ($i)")
end
```

Programs read **standard input** with `readline()` (one line, without the newline) or `readlines()` (all lines). Text input must be converted with `parse`:

```julia
println("What is your name?")
name = readline()
n = parse(Int, readline())
println("Hello, $name. Twice $n is $(2n).")
```
```stdin
Grace
21
```

The **Program input (stdin)** box under each runnable example holds the text sent to standard input; edit it and run again. For a whole stream of input, loop over `eachline()`:

```julia
total = 0.0
count = 0
for line in eachline()
    isempty(strip(line)) && continue     # skip blank lines
    global total += parse(Float64, line)
    global count += 1
end
println("$count numbers, mean = $(total / count)")
```
```stdin
3.5
4.25

10
```

The `global` keyword is needed because a `for` loop at the top level of a *file* introduces a new scope, and assigning to `total` inside it would otherwise create a new local variable. Module 3 explains the scope rules; the cleaner fix, as always, is to put the code in a function.

### Projects and packages

Real Julia work happens in a **project**: a folder with a `Project.toml` listing the packages it depends on and a `Manifest.toml` recording their exact versions, so the environment can be reproduced anywhere. Packages are installed with the built-in package manager:

```julia norun
using Pkg
Pkg.activate(".")            # use the project in the current folder (creates Project.toml)
Pkg.add("Plots")             # install a package and record it
using Plots                  # load it
plot(sin, 0, 2π)
```

In the REPL you would type `]` and then `activate .` and `add Plots`. The **General registry** lists all registered packages; Module 12 covers projects, environments and writing your own package. The examples in this course use only Julia's **standard library** (`LinearAlgebra`, `Statistics`, `Random`, `Printf`, `Dates`, `SparseArrays`, `Test`, …), which ships with Julia and needs no installation.

## Exercises

:::exercise Temperature conversions
Write two functions:

- `c_to_f(c)` converts degrees Celsius to Fahrenheit: F = 9/5 · C + 32.
- `f_to_c(f)` converts the other way.

They should work for integers and floating-point numbers alike, and `f_to_c(c_to_f(x))` should give back `x` (up to rounding).

```julia starter
c_to_f(c) = 9 / 5 * c
f_to_c(f) = f - 32
```

```julia solution
c_to_f(c) = 9 / 5 * c + 32
f_to_c(f) = (f - 32) * 5 / 9
```

```julia tests
@check_close c_to_f(0) 32.0
@check_close c_to_f(100) 212.0
@check_close c_to_f(-40) -40.0
@check_close c_to_f(37.0) 98.6 1e-9
@check_close f_to_c(212) 100.0
@check_close f_to_c(-40.0) -40.0
@check_close f_to_c(c_to_f(23.7)) 23.7 1e-12
check_done()
```

**Line by line.** A one-line definition `name(args) = expression` defines a function whose value is the expression. `9 / 5` is `1.8` because `/` always produces a floating-point number, so `c_to_f(0)` is `32.0` even for an integer argument; in C, `9 / 5` would be the integer 1 and the formula would silently be wrong. In `f_to_c`, the parentheses matter: `f - 32 * 5 / 9` would multiply first. The round trip `f_to_c(c_to_f(x))` gives `x` back up to floating-point rounding, which is why the test uses `@check_close` with a tolerance instead of an exact comparison (Module 2 explains why exact comparison of floating-point results is fragile).
:::

:::exercise Quadratic roots
Write `quadratic_roots(a, b, c)` that returns the two real roots of a x² + b x + c = 0 as a **tuple** `(x1, x2)` with `x1 <= x2`. If the discriminant b² − 4ac is negative, return `nothing`. You may assume `a != 0`.

To return two values, write `return (x1, x2)` (a tuple, Module 5); the caller can unpack it with `x1, x2 = quadratic_roots(1, -3, 2)`. Use `sqrt` for the square root and `if … else … end` for the test (Module 3 has the details, but the syntax is what you'd guess).

```julia starter
function quadratic_roots(a, b, c)
    d = b^2 - 4a*c
    x1 = (-b - sqrt(d)) / 2a
    x2 = (-b + sqrt(d)) / 2a
    return (x1, x2)
end
```

```julia solution
function quadratic_roots(a, b, c)
    d = b^2 - 4a * c
    if d < 0
        return nothing
    end
    s = sqrt(d)
    x1 = (-b - s) / (2a)
    x2 = (-b + s) / (2a)
    return x1 <= x2 ? (x1, x2) : (x2, x1)
end
```

```julia tests
@check_eq quadratic_roots(1, -3, 2) (1.0, 2.0)
@check_eq quadratic_roots(1, 2, 1) (-1.0, -1.0)
@check_eq quadratic_roots(1, 0, 1) nothing
@check_eq quadratic_roots(-1, 0, 4) (-2.0, 2.0)
r = quadratic_roots(2.0, -1.0, -6.0)
@check r isa Tuple
@check_close r[1] -1.5
@check_close r[2] 2.0
check_done()
```

**Line by line.** `4a * c` uses a numeric-literal coefficient: `4a` is `4 * a`. Without the `d < 0` test, `sqrt` of a negative `Float64` throws a `DomainError` (Julia does not silently return NaN, and `sqrt(-1 + 0im)` gives a complex result if that is what you want). `(2a)` in parentheses matters only for readability here, because `/ 2a` already parses as `/ (2a)`: a numeric-literal coefficient binds more tightly than division, a convenience that occasionally surprises people. When `a < 0`, `-b - s` over a negative denominator is the *larger* root, so the final line orders them: `cond ? x : y` is the ternary operator (Module 3). Returning `nothing` is Julia's idiomatic "no result"; the caller tests it with `isnothing(r)` or `r === nothing`.
:::

## Challenge questions

**1.** Julia compiles a separate version of a function for every combination of argument types it is called with. What problem could this cause, and why is it usually not one?

:::answer Answer
In principle, a function with many arguments called with many different types could produce a huge number of compiled versions ("code bloat"), each costing compilation time and memory. In practice, real programs call each function with only a few type combinations, so only those are compiled. Julia also has heuristics that avoid specialising in some cases (for example on arguments that are only passed through to other functions, or on `Function`, `Type` and `Vararg` arguments that are not called), and functions taking abstract containers such as `Vector{Any}` get one generic compiled version. When compilation latency itself matters, package authors use *precompilation* so that the common specialisations are compiled once and cached on disk.
:::

**2.** A colleague benchmarks `f(x) = sum(sin.(x))` by calling it once with `@time` on a vector of ten elements and concludes Julia is slow. What went wrong, and how should it be measured?

:::answer Answer
The single call included compiling `f`, `sin.` (the broadcast machinery) and `sum` for those argument types, which can take tens or hundreds of milliseconds, while the actual work is nanoseconds. Measure after a warm-up call, on realistic input sizes, and preferably many times: `f(x); @time f(x)`, or with the BenchmarkTools.jl package, `@btime f($x)`, which runs the call repeatedly and reports the minimum. Also make sure the code being timed is inside a function rather than using global variables.
:::

**3.** Why does Julia index arrays from 1, when C, Python and Java index from 0? Is either choice "right"?

:::answer Answer
Julia follows mathematical notation (vectors x₁ … xₙ, matrices a₁₁ … aₘₙ) and the scientific-computing tradition of Fortran, MATLAB, R and Mathematica, which makes formulas from papers translate directly into code. Zero-based indexing comes from C, where `a[i]` is the address of `a` plus `i` elements, an *offset*. Neither is objectively right (Dijkstra argued for 0-based half-open ranges; mathematicians write 1-based). In Julia the question matters less than you would expect, because idiomatic code iterates with `for x in v`, `eachindex(v)` or `axes(A, 1)` rather than hard-coding 1 or `length(v)`, and arrays with arbitrary index ranges (OffsetArrays.jl) work with all such generic code.
:::

## Module project: an RPN calculator

**Goal.** A calculator in **reverse Polish notation** (RPN), the notation of HP scientific calculators and of the stack machines inside many interpreters: operands come first, and each operator acts on the values already entered. `3 4 + 2 *` means (3 + 4) × 2 = 14.

The program reads lines from standard input; each line holds tokens separated by spaces:

- a number is pushed onto a **stack**;
- `+ - * / ^` pop two values `a` (pushed first) and `b`, and push `a op b`;
- `sqrt`, `neg` and `inv` pop one value and push the result;
- `dup` duplicates the top value, `swap` exchanges the top two, `drop` removes the top one;
- `p` prints the top value, `s` prints the whole stack.

At the end of each line, the program prints the line and the top of the stack. Errors (unknown token, not enough values on the stack, a number that doesn't parse) are reported with the line number and the offending token, and the program continues with the next line.

:::answer Full solution with line-by-line explanation
```julia
const BINARY = Dict("+" => +, "-" => -, "*" => *, "/" => /, "^" => ^)
const UNARY = Dict("sqrt" => sqrt, "neg" => -, "inv" => inv)

function need(stack, n, tok)
    length(stack) >= n || error("'$tok' needs $n value(s), the stack has $(length(stack))")
end

function apply!(stack, tok)
    if haskey(BINARY, tok)
        need(stack, 2, tok)
        b = pop!(stack)
        a = pop!(stack)
        push!(stack, BINARY[tok](a, b))
    elseif haskey(UNARY, tok)
        need(stack, 1, tok)
        push!(stack, UNARY[tok](pop!(stack)))
    elseif tok == "dup"
        need(stack, 1, tok)
        push!(stack, stack[end])
    elseif tok == "swap"
        need(stack, 2, tok)
        stack[end], stack[end-1] = stack[end-1], stack[end]
    elseif tok == "drop"
        need(stack, 1, tok)
        pop!(stack)
    elseif tok == "p"
        need(stack, 1, tok)
        println("  top = ", stack[end])
    elseif tok == "s"
        println("  stack = ", stack)
    else
        x = tryparse(Float64, tok)
        x === nothing && error("unknown token '$tok'")
        push!(stack, x)
    end
    return stack
end

function run_calculator(io)
    for (lineno, line) in enumerate(eachline(io))
        tokens = split(line)
        isempty(tokens) && continue
        stack = Float64[]
        try
            for tok in tokens
                apply!(stack, tok)
            end
            result = isempty(stack) ? "(empty)" : string(stack[end])
            println(rpad(line, 28), " => ", result)
        catch e
            e isa ErrorException || e isa DomainError || rethrow()
            println(rpad(line, 28), " !! line $lineno: ", sprint(showerror, e))
        end
    end
end

run_calculator(stdin)
```
```stdin
3 4 + 2 *
2 sqrt dup *
1 2 3 4 5 + + + + s
10 3 /
2 0.5 ^ inv
5 1 2 + 4 * + 3 -
1 +
2 3 swap - p
4 hello *
9 neg sqrt
```

**Structure.** The calculator state is a `Vector{Float64}` used as a stack: `push!` adds at the end and `pop!` removes and returns the last element, both in constant time. (Functions whose names end in `!` modify their arguments: a Julia convention, Module 3.)

**Tables of operations.** `BINARY` and `UNARY` are dictionaries (Module 5) from the token to the **function** that implements it: in Julia, `+`, `sqrt` and `inv` are ordinary values that can be stored and called later, so `BINARY["*"](a, b)` is just `*(a, b)`. Adding an operator is one entry in a table instead of another branch. `const` marks these globals as never being reassigned, so code using them stays fast (Module 15).

**Popping in the right order.** For `a b -`, the value pushed first is `a`, but `pop!` returns the *last* value, so `b` must be popped first. Getting this backwards is the classic RPN bug (it would compute `b - a`).

**Error handling.** `need` checks the stack depth and calls `error(msg)`, which throws an `ErrorException` carrying the message. `tryparse(Float64, tok)` returns `nothing` instead of throwing when a token isn't a number. In `run_calculator`, `try … catch e` (Module 11) catches the error for one line, reports it, and moves on to the next. `sprint(showerror, e)` turns any exception into the same message Julia would print. The line `e isa ErrorException || e isa DomainError || rethrow()` handles only the two kinds of error the calculator expects: our own `error(…)` calls, and the `DomainError` that `sqrt(-9.0)` throws for `9 neg sqrt`. Any *other* exception would be a bug in the calculator itself, and `rethrow()` passes it on so that it stops the program loudly instead of being hidden. (To get complex results instead, put `x -> sqrt(complex(x))` in the `UNARY` table.)

**Formatting.** `enumerate` yields `(index, value)` pairs, so each line knows its number. `split(line)` splits on any run of whitespace. `rpad(line, 28)` pads the echo to 28 characters so the results line up.

**Extensions to try.** Add `sin`, `cos`, `exp`, `log` with one line each; add variables (`x =` stores the top of the stack in a dictionary, `x` pushes it); keep the stack across lines so that the calculator behaves like a real HP; and accept `pi` and `e` as constants (`π` and `ℯ` in Julia).
:::
