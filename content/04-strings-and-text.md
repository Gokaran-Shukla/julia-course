---
title: Strings and Text
part: Part I · Foundations
focus: ★★ Important
time: 7 h
summary: String literals, escapes, triple-quoted and raw strings; concatenation, repetition and interpolation; characters and Unicode; UTF-8 and why string indices are byte positions (StringIndexError, eachindex, nextind, length vs ncodeunits); substrings as views; the everyday toolbox (split, join, strip, replace, occursin, findfirst, startswith, lpad, parse, tryparse); formatted output with Printf; regular expressions with captures and named groups; building strings efficiently with IOBuffer, sprint and join; bytes and encodings. Project: a reader for XYZ molecule files that reports the chemical formula, molar mass, centre of mass and bonds.
---

Scientific programs spend a surprising amount of their code on text: parsing input files and command lines, writing results and reports, naming files, handling units. Julia's strings are **Unicode** throughout (stored as UTF-8), immutable, and come with a complete toolbox including regular expressions and C-style formatted output. The one thing that surprises everyone coming from Python or C is that **string indices are byte positions**, not character positions; this module explains why and how to work with it.

## 4.1 String basics

```julia
s = "Hello"
t = "world"
println(s * ", " * t * "!")          # * concatenates strings (it is the "product" of strings)
println("ab"^3)                      # ^ repeats: "ababab"
println("$s, $(t)! 2 + 2 = $(2 + 2)")  # interpolation; $(t)! because t! would be a name
println(string("x = ", 1.5, ", n = ", 3))   # string() converts and concatenates anything
println(length(s), " ", uppercase(s), " ", reverse(s))
println(s[1], " ", s[end], " ", s[2:4])     # a Char, a Char, and a String
println(typeof(s[1]), " ", typeof(s[2:4]))
println("tab:\t| newline escaped: \\n | quote: \" | dollar: \$ | unicode: \u03b1")
```

- Julia uses `*` for concatenation, because string concatenation is non-commutative like multiplication (and `+` would suggest commutativity). `^` repeats.
- `s[i]` is a **`Char`** (a single Unicode character, written `'a'`); `s[i:j]` is a `String`. `s[end]` is the last character.
- In `"$(t)!"` the parentheses are needed because `!` can be part of a Julia name (`push!`), so `"$t!"` would look for a variable called `t!`.
- Escapes are as in C: `\n`, `\t`, `\\`, `\"`, plus `\$` for a literal dollar sign and `\u03b1` for a Unicode code point.

Two other literal forms are useful for longer text:

```julia
poem = """
    Triple-quoted strings can span lines.
      Common indentation is removed,
    and "quotes" need no escaping.
    """
print(poem)
path = raw"C:\data\new\table.csv"     # raw string: no escapes, no interpolation
println(path)
println(raw"$x is not interpolated here")
```

Triple-quoted strings remove the indentation shared by all lines, so they can be indented along with the surrounding code. Raw strings `raw"…"` are handy for Windows paths, LaTeX and regular expressions full of backslashes.

## 4.2 Characters, Unicode and UTF-8

A `Char` is a Unicode **code point**: `'A'` is U+0041, `'α'` is U+03B1, `'😀'` is U+1F600. Strings are stored in **UTF-8**, which encodes each code point in 1 to 4 bytes: ASCII characters take one byte, Greek and accented Latin letters two, most CJK characters three, and emoji four.

```julia
for c in ['A', 'é', 'α', '中', '😀']
    println(c, "  U+", string(Int(c), base=16, pad=4), "  ", ncodeunits(string(c)), " byte(s)  ",
            codeunits(string(c)))
end
s = "αβγ = π/2"
println(length(s), " characters, ", ncodeunits(s), " bytes")
println(isletter('α'), " ", isdigit('7'), " ", isspace('\t'), " ", uppercase('ß'), " ", 'a' + 1)
```

UTF-8 is compact for mostly-ASCII text and is the encoding of almost every file and web page, which is why Julia stores strings this way. The price: since characters have different widths, finding the 100th character requires scanning from the start. Julia therefore **indexes strings by byte position** (code unit), which is O(1), and refuses to index into the middle of a character:

```julia
s = "αβγ"
println(s[1])        # α occupies bytes 1-2
println(s[3])        # β starts at byte 3
println(collect(eachindex(s)))   # the valid indices: 1, 3, 5
```

```julia error
s = "αβγ"
println(s[2])        # byte 2 is inside α
```

The rules for working with Unicode strings correctly are short:

- **Iterate** instead of indexing: `for c in s` visits characters, whatever their width.
- When you need positions, get them from the string: `eachindex(s)`, `firstindex(s)`, `lastindex(s)`, `nextind(s, i)`, `prevind(s, i)`, `findfirst(…)`. Never compute `i + 1`.
- `length(s)` counts characters (O(n)); `ncodeunits(s)` or `sizeof(s)` counts bytes (O(1)).
- `collect(s)` gives a `Vector{Char}`, which *can* be indexed by character number, at the cost of 4 bytes per character.
- For ASCII-only data (most numeric files), byte index and character index coincide, so `s[i]` is safe.

```julia
s = "naïve café"
for (i, c) in pairs(s)                  # pairs gives (byte index, Char)
    print(i, ":", c, " ")
end
println()
i = findfirst('c', s)
println("c at byte ", i, "; next character starts at ", nextind(s, i))
chars = collect(s)
println(chars[3], " ", length(chars))   # the 3rd character, by character position
println(first(s, 5), "|", last(s, 4))   # first/last n characters (Unicode-safe)
```

:::quiz single
What do `length("Größe")` and `ncodeunits("Größe")` return?
- [ ] 5 and 5
- [x] 5 and 7
- [ ] 7 and 5
- [ ] 6 and 7
> "Größe" has five characters. In UTF-8, `ö` and `ß` take two bytes each, so the string occupies 7 bytes. `length` counts characters (by scanning); `ncodeunits` counts bytes, which is also the range of valid byte indices `1:7` (not all of which start a character).
:::

## 4.3 The everyday toolbox

```julia
line = "  temperature = 23.5 , pressure=1013.25  "
println(repr(strip(line)))                     # remove leading/trailing whitespace
parts = split(strip(line), ',')                # split at commas
println(parts)
for p in parts
    key, value = strip.(split(p, '='))         # strip. applies strip to each piece
    println(rpad(key, 12), "→ ", parse(Float64, value))
end
println(join(["a", "b", "c"], ", ", " and ")) # join with a separator (and a last separator)
println(replace("2023-11-05", "-" => "/"))
println(replace("x1 y2 z3", "1" => "one", "2" => "two"))
println(occursin("pres", line), " ", startswith("data.csv", "data"), " ", endswith("data.csv", ".csv"))
println(findfirst("=", line), " ", findlast('e', line))
println(lpad("7", 3, '0'), " ", rpad("ok", 6, '.'), "|")
println(split("a  b   c"), " ", split("a,,b", ","), " ", split("one two three", limit=2))
println(chomp("line\n"), "|", lowercase("ÉCOLE"), " ", titlecase("the julia language"))
println(tryparse(Int, "12x"), " ", tryparse(Float64, "1e3"), " ", parse(Int, "ff", base=16))
```

A few details worth knowing:

- `split` with no separator splits on runs of whitespace and drops empty pieces; with an explicit separator, consecutive separators produce empty strings.
- `split` returns **`SubString`s**: views into the original string that share its memory (no copying). They behave like strings everywhere; call `String(sub)` if you need an independent copy.
- `parse(T, s)` throws on bad input; `tryparse(T, s)` returns `nothing`, which is the better choice when bad input is expected.
- `findfirst(pattern, s)` returns a range of byte indices for a string pattern and a single index for a `Char`, or `nothing` if not found.

```julia
s = "The quick brown fox"
w = split(s)
println(typeof(w[2]), " ", w[2])
println(w[2].string === s)         # a SubString keeps a reference to its parent string
r = findfirst("brown", s)
println(r, " ", s[r])
println(findfirst("purple", s) === nothing)
println(count('o', s), " ", count(isuppercase, s))
println(sort(collect(Set(lowercase(filter(isletter, s))))))
```

## 4.4 Formatted output

String interpolation prints numbers in full precision. For tables and reports you want control over width and digits, which the **Printf** standard library provides with C's format language:

```julia
using Printf

@printf("%d items at %.2f each = %8.3f\n", 3, 1.5, 4.5)
@printf("%-10s|%10s|\n", "left", "right")
@printf("%e  %.3e  %g  %g\n", 12345.678, 0.000123, 0.0001, 1e20)
@printf("%5.1f%%\n", 93.456)                  # %% prints a percent sign
@printf("%x %X %o\n", 255, 255, 8)            # hexadecimal and octal
s = @sprintf("%06.2f", 3.14159)               # format into a string instead of printing
println(s)

println("Element   Z       mass")
for (name, Z, m) in [("H", 1, 1.008), ("C", 6, 12.011), ("Fe", 26, 55.845)]
    @printf("%-8s %3d  %9.4f\n", name, Z, m)
end
```

| Spec | Meaning | Example |
|---|---|---|
| `%d` | integer | `%5d` → `   42` |
| `%f` | fixed point | `%.3f` → `3.142` |
| `%e` | scientific | `%.2e` → `3.14e+00` |
| `%g` | shortest of `%f` and `%e` | `%g` → `3.14159` |
| `%s` | anything, via `print` | `%-6s` → `ab    ` |
| width, `-`, `0` | minimum width, left-align, zero-pad | `%-8.2f`, `%08.3f` |

For quick rounding without Printf, use `round(x; digits=3)` or `round(x; sigdigits=4)`.

## 4.5 Regular expressions

A **regular expression** describes a pattern of text. Julia uses PCRE (Perl-compatible) syntax, written as `r"…"` literals:

```julia
text = "Run 12 finished at T = 300.5 K with E = -1.234e-2 eV; run 13 at T = 310 K."
println(occursin(r"\d+", text))                         # contains a digit?
m = match(r"T = (\d+(?:\.\d+)?) K", text)               # first match, with a capture group
println(m.match, " → captured ", m.captures[1])
println([parse(Float64, m[1]) for m in eachmatch(r"T = ([\d.]+) K", text)])
numbers = [m.match for m in eachmatch(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", text)]
println(numbers)
m = match(r"(?<key>\w+) = (?<value>[-\d.e]+) (?<unit>\w+)", text)   # named groups
println(m[:key], " | ", m[:value], " | ", m[:unit])
println(replace(text, r"\s+" => " "))                  # collapse whitespace
println(replace("2023-11-05", r"(\d+)-(\d+)-(\d+)" => s"\3.\2.\1"))   # s"…" refers to groups
println(match(r"^\s*#", "   # a comment") !== nothing)
```

| Pattern | Matches |
|---|---|
| `\d`, `\w`, `\s` | a digit, a word character, whitespace (`\D`, `\W`, `\S`: the opposite) |
| `.` | any character except newline |
| `[abc]`, `[a-z]`, `[^0-9]` | one of a set, a range, not in a set |
| `*`, `+`, `?`, `{2,4}` | 0 or more, 1 or more, optional, 2 to 4 repetitions |
| `^`, `$` | start and end of the string (or line, with the `m` flag) |
| `( … )`, `(?: … )`, `(?<name> … )` | capture group, non-capturing group, named group |
| `a\|b` | either `a` or `b` |

Flags follow the closing quote: `r"hello"i` ignores case, `r"…"x` allows whitespace and comments inside the pattern for readability. Regular expressions are compiled once, when the literal is parsed, so using them in a loop is cheap.

:::quiz multi
Which statements about Julia strings are true? (Select all that apply.)
- [x] `s[i]` with a byte index in the middle of a multi-byte character throws a `StringIndexError`
- [ ] `length(s)` is O(1) for every string
- [x] `split` returns `SubString`s that share memory with the original string
- [x] `tryparse(Int, "abc")` returns `nothing` instead of throwing
- [ ] strings are mutable, so `s[1] = 'H'` changes the first character
> Indices are byte positions, and only those that start a character are valid. `length` must scan the UTF-8 bytes, so it is O(n); `ncodeunits` is O(1). `split` produces views. Strings are immutable: build a new one (`"H" * s[nextind(s, 1):end]`) or work with a `Vector{Char}` or an `IOBuffer`.
:::

## 4.6 Building strings efficiently

Strings are **immutable**: every `*` creates a new string and copies both operands. Building a long string by repeated concatenation in a loop therefore copies the growing result again and again, which is O(n²):

```julia
function build_concat(n)
    s = ""
    for i in 1:n
        s *= string(i, ",")           # copies everything built so far, every time
    end
    return s
end

function build_iobuffer(n)
    io = IOBuffer()                   # an in-memory stream that grows efficiently
    for i in 1:n
        print(io, i, ",")
    end
    return String(take!(io))          # take the accumulated bytes as a String
end

build_join(n) = join(1:n, ",") * ","

build_concat(10); build_iobuffer(10); build_join(10)      # compile first
for f in (build_concat, build_iobuffer, build_join)
    t = @elapsed s = f(10_000)
    println(rpad(string(f), 15), round(t * 1000; digits=2), " ms, ", length(s), " characters")
end
println(build_concat(5) == build_iobuffer(5) == build_join(5))
```

`IOBuffer` is a growable byte buffer that you can `print` and `write` into like a file; `take!` hands its contents over without copying. `sprint(f, args...)` is a shortcut that creates the buffer, calls `f(io, args...)` and returns the string. `join` builds directly from a collection. All three are linear.

```julia
s = sprint() do io
    for k in 1:3
        println(io, "line ", k)
    end
end
print(s)
println(sprint(show, [1.0, 2.0]), "  ", repr(1//3), "  ", string(:symbol))
```

### Bytes

When you need to process raw bytes (binary formats, checksums, fast ASCII parsing), view a string as its code units:

```julia
s = "Julia ♥"
b = codeunits(s)                 # a read-only view of the bytes, no copy
println(b, " ", length(b))
v = Vector{UInt8}(s)             # a mutable copy of the bytes
v[1] = UInt8('j')
println(String(v))               # bytes → String (takes ownership of v)
println(isvalid(String, UInt8[0xff, 0x41]))   # 0xff can never appear in UTF-8
println(sum(b), " ", bitstring(b[end]))
```

## Exercises

:::exercise Caesar cipher and palindromes
Write two functions:

- `caesar(s, k)` shifts every ASCII letter of `s` forward by `k` places in the alphabet, wrapping around (`'z'` + 1 = `'a'`), preserving case, and leaving every other character unchanged (including non-ASCII letters). `k` may be negative or larger than 26.
- `is_palindrome(s)` returns `true` if `s` reads the same backwards after removing everything that isn't a letter or a digit and ignoring case. It must work for Unicode text: compare the letters as they are after `lowercase`, without removing accents, so that `"Ésope reste ici et se reposé"` is a palindrome but `"Ésope reste ici et se repose"` is not.

```julia starter
function caesar(s, k)
    return s
end

is_palindrome(s) = s == reverse(s)
```

```julia solution
function shift_letter(c::Char, k, base::Char)
    return Char(base + mod(c - base + k, 26))
end

function caesar(s, k)
    return map(s) do c
        if 'a' <= c <= 'z'
            shift_letter(c, k, 'a')
        elseif 'A' <= c <= 'Z'
            shift_letter(c, k, 'A')
        else
            c
        end
    end
end

function is_palindrome(s)
    chars = [lowercase(c) for c in s if isletter(c) || isdigit(c)]
    return chars == reverse(chars)
end
```

```julia tests
@check_eq caesar("abc", 1) "bcd"
@check_eq caesar("xyz", 3) "abc"
@check_eq caesar("Hello, World!", 13) "Uryyb, Jbeyq!"
@check_eq caesar(caesar("Julia 1.11", 7), -7) "Julia 1.11"
@check_eq caesar("Zebra", 26 * 4 + 1) "Afcsb"
@check_eq caesar("café ñ", 1) "dbgé ñ"
@check is_palindrome("A man, a plan, a canal: Panama!")
@check is_palindrome("No 'x' in Nixon")
@check !is_palindrome("Julia")
@check is_palindrome("Ésope reste ici et se reposé")
@check !is_palindrome("Ésope reste ici et se repose")
@check is_palindrome("")
check_done()
```

**Line by line.** Characters support arithmetic with integers: `c - 'a'` is the offset of `c` in the alphabet (an `Int`), and `'a' + n` is the character `n` places after `'a'`. `mod(…, 26)` wraps around and, unlike `%`, always returns a value in `0:25`, so negative shifts work. `map(f, s)` applied to a string maps each character and builds a new string from the results (a do-block supplies `f`). The range tests `'a' <= c <= 'z'` restrict the cipher to ASCII letters, so `é` and `ñ` pass through unchanged. For the palindrome, a comprehension with a filter (`for c in s if …`, Module 5) collects the lowercased letters and digits into a `Vector{Char}`, which is compared with its reverse: working with characters rather than byte indices makes this correct for any Unicode text. The two "Ésope" sentences differ only in the accent of the last letter, and only the one with matching accents is a palindrome.
:::

:::exercise Parsing physical quantities
Write `parse_quantity(s)` that recognises a number followed by an optional unit, such as `"12.5 kg"`, `"-3e-3 m"`, `"6.02E23"`, `"+0.5µs"` or `"  42 Ω "`, and returns a tuple `(value::Float64, unit::String)` with the unit `""` if there is none. Leading and trailing whitespace is allowed, the space between number and unit is optional, and the unit consists of letters (including Unicode letters such as `µ` and `Ω`), optionally followed by `^` and an integer exponent (`"9.81 m/s^2"` is *not* required, but `"3 m^2"` and `"1 s^-1"` are). Return `nothing` if the string doesn't match. Use a regular expression with captures.

```julia starter
function parse_quantity(s)
    parts = split(s)
    return (parse(Float64, parts[1]), parts[2])
end
```

```julia solution
const QUANTITY = r"^\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(\p{L}+(?:\^[-+]?\d+)?)?\s*$"

function parse_quantity(s)
    m = match(QUANTITY, s)
    m === nothing && return nothing
    value = parse(Float64, m[1])
    unit = m[2] === nothing ? "" : String(m[2])
    return (value, unit)
end
```

```julia tests
@check_eq parse_quantity("12.5 kg") (12.5, "kg")
@check_eq parse_quantity("-3e-3 m") (-0.003, "m")
@check_eq parse_quantity("6.02E23") (6.02e23, "")
@check_eq parse_quantity("+0.5µs") (0.5, "µs")
@check_eq parse_quantity("  42 Ω ") (42.0, "Ω")
@check_eq parse_quantity("3 m^2") (3.0, "m^2")
@check_eq parse_quantity("1 s^-1") (1.0, "s^-1")
@check_eq parse_quantity(".25 eV") (0.25, "eV")
@check_eq parse_quantity("kg 12") nothing
@check_eq parse_quantity("12.5 kg m") nothing
@check_eq parse_quantity("") nothing
@check parse_quantity("7 K")[2] isa String
check_done()
```

**Line by line.** The pattern is anchored with `^…$` so that the whole string must match, not just a piece of it. The number is `[-+]?` (optional sign), then either digits with an optional decimal point and fraction (`\d+\.?\d*`) or a leading-dot fraction (`\.\d+`), then an optional exponent `(?:[eE][-+]?\d+)?`; `(?: … )` groups without capturing, so only the whole number is capture 1. `\p{L}+` matches one or more Unicode **letters** (`\w` would also accept digits and underscores), and the unit, with its optional `^exponent`, is capture 2, itself optional, so `m[2]` is `nothing` when there's no unit. `parse(Float64, …)` accepts exactly the number syntax the pattern allows. The capture is a `SubString`, converted with `String(…)` so the result doesn't keep the whole input alive. Defining the regex as a `const` global compiles it once.
:::

## Challenge questions

**1.** Why does Julia use byte indices for strings when Python uses character indices? What does Python do differently internally?

:::answer Answer
With variable-width UTF-8, character indexing would be O(n): to find character 1000 you must decode the 999 before it. Julia keeps UTF-8 (compact, the universal file and network encoding, no conversion when reading or writing) and exposes the O(1) byte positions, with `nextind`, `eachindex` and iteration to move between characters correctly. Python 3 instead stores each string in a fixed-width encoding chosen per string (1, 2 or 4 bytes per character, PEP 393), so indexing is O(1) by character, at the price of converting to and from UTF-8 on every I/O operation and of using up to 4 bytes per character for a string containing a single emoji.
:::

**2.** A program builds a 50 MB report by `report *= line` inside a loop over a million lines, and takes minutes. Explain the cost and give two fixes.

:::answer Answer
Strings are immutable, so each `*=` allocates a new string and copies the entire report built so far. Over a million lines the total copying is about n²/2 line-lengths: terabytes of memory traffic for a 50 MB result. Fixes: write the lines into an `IOBuffer` (or directly to the output file) with `print(io, line)`, then `String(take!(io))` once at the end; or collect the lines in a `Vector{String}` and call `join(lines, "\n")`, which computes the total size and copies each line exactly once.
:::

**3.** `split("a,b,,c", ",")` returns four pieces, one of them empty, while `split("a b  c")` returns three. Why the difference, and when does each behaviour matter?

:::answer Answer
With an explicit separator, `split` treats each occurrence as a field boundary, so two consecutive commas delimit an empty field, which is what CSV-like data needs: an empty field is a missing value and must keep the columns aligned. With no separator, `split` uses whitespace runs as separators and drops empty pieces (`keepempty=false`), which is what you want for human-formatted text where the amount of spacing is not meaningful. The behaviour can be chosen explicitly with the `keepempty` keyword.
:::

## Module project: reading XYZ molecule files

**Goal.** The **XYZ format** is the simplest and most widespread file format for molecular geometries: the first line is the number of atoms, the second a free-text comment, then one line per atom with the element symbol and the x, y, z coordinates in ångström. Write a program that reads an XYZ file from standard input and prints:

1. the comment and the number of atoms (checking that it matches the header);
2. the **chemical formula** in Hill order (C first, then H, then the other elements alphabetically; counts of 1 omitted), e.g. `C2H6O`;
3. the **molar mass** in g/mol, from a table of standard atomic weights;
4. the **centre of mass**;
5. the list of **bonds**: pairs of atoms closer than 1.15 times the sum of their covalent radii, with their lengths;
6. a clear error message with the line number for malformed lines.

:::answer Full solution with line-by-line explanation
```julia
using Printf

# standard atomic weights (g/mol) and covalent radii (Å) for common elements
const MASS = Dict("H" => 1.008, "C" => 12.011, "N" => 14.007, "O" => 15.999, "F" => 18.998,
                  "P" => 30.974, "S" => 32.06, "Cl" => 35.45, "Br" => 79.904, "Si" => 28.085)
const RADIUS = Dict("H" => 0.31, "C" => 0.76, "N" => 0.71, "O" => 0.66, "F" => 0.57,
                    "P" => 1.07, "S" => 1.05, "Cl" => 1.02, "Br" => 1.20, "Si" => 1.11)

struct Atom
    element::String
    x::Float64
    y::Float64
    z::Float64
end

function parse_atom(line, lineno)
    fields = split(line)
    length(fields) == 4 || error("line $lineno: expected 'Element x y z', got $(repr(line))")
    el = titlecase(fields[1])                       # accept "cl" or "CL" as "Cl"
    haskey(MASS, el) || error("line $lineno: unknown element $(repr(fields[1]))")
    coords = tryparse.(Float64, fields[2:4])
    any(isnothing, coords) && error("line $lineno: bad coordinate in $(repr(line))")
    return Atom(el, coords...)
end

function read_xyz(io)
    lines = readlines(io)
    length(lines) >= 2 || error("file too short: need a count line and a comment line")
    n = tryparse(Int, strip(lines[1]))
    n === nothing && error("line 1: expected the number of atoms, got $(repr(lines[1]))")
    comment = strip(lines[2])
    body = filter(!isempty ∘ strip, lines[3:end])
    length(body) == n || error("header says $n atoms but the file has $(length(body)) atom lines")
    atoms = [parse_atom(l, k + 2) for (k, l) in enumerate(body)]
    return comment, atoms
end

function hill_formula(atoms)
    counts = Dict{String,Int}()
    for a in atoms
        counts[a.element] = get(counts, a.element, 0) + 1
    end
    order = String[]
    if haskey(counts, "C")                          # Hill order: C, H, then alphabetical
        push!(order, "C")
        haskey(counts, "H") && push!(order, "H")
    end
    append!(order, sort([e for e in keys(counts) if !(e in order)]))
    io = IOBuffer()
    for e in order
        print(io, e, counts[e] == 1 ? "" : counts[e])
    end
    return String(take!(io))
end

molar_mass(atoms) = sum(MASS[a.element] for a in atoms)

function centre_of_mass(atoms)
    M = molar_mass(atoms)
    cx = sum(MASS[a.element] * a.x for a in atoms) / M
    cy = sum(MASS[a.element] * a.y for a in atoms) / M
    cz = sum(MASS[a.element] * a.z for a in atoms) / M
    return (cx, cy, cz)
end

distance(a::Atom, b::Atom) = sqrt((a.x - b.x)^2 + (a.y - b.y)^2 + (a.z - b.z)^2)

function bonds(atoms; tolerance=1.15)
    result = Tuple{Int,Int,Float64}[]
    for i in 1:length(atoms), j in i+1:length(atoms)
        d = distance(atoms[i], atoms[j])
        limit = tolerance * (RADIUS[atoms[i].element] + RADIUS[atoms[j].element])
        d <= limit && push!(result, (i, j, d))
    end
    return result
end

function report(io)
    comment, atoms = read_xyz(io)
    println("Molecule:   ", comment)
    println("Atoms:      ", length(atoms))
    println("Formula:    ", hill_formula(atoms))
    @printf("Molar mass: %.3f g/mol\n", molar_mass(atoms))
    @printf("Centre of mass: (%.4f, %.4f, %.4f) Å\n", centre_of_mass(atoms)...)
    bs = bonds(atoms)
    println("Bonds (", length(bs), "):")
    for (i, j, d) in bs
        label = string(atoms[i].element, i, "–", atoms[j].element, j)
        @printf("  %-10s %6.3f Å\n", label, d)
    end
end

report(stdin)
```
```stdin
9
ethanol, CH3-CH2-OH (approximate geometry)
C   -0.0011   -0.0094    0.0000
C    1.5131   -0.0094    0.0000
O    2.0014    1.3365    0.0000
H   -0.3965   -1.0310    0.0000
H   -0.3961    0.5023    0.8890
H   -0.3961    0.5023   -0.8890
H    1.8936   -0.5268    0.8888
H    1.8936   -0.5268   -0.8888
H    2.9614    1.3010    0.0000
```

**Data tables.** Atomic masses and covalent radii are `Dict`s from symbol to value (Module 5), declared `const` because they never change.

**A small type.** `struct Atom` groups an element symbol and three coordinates into one value (Module 7 covers structs). `Atom(el, coords...)` calls its constructor, splatting the three parsed coordinates as separate arguments.

**Parsing with errors that help.** `parse_atom` receives the line *and* its line number so every error names the place to fix. `titlecase` normalises the element symbol. `tryparse.(Float64, fields[2:4])` applies `tryparse` to each of the three fields (the dot is broadcasting, Module 6) and `any(isnothing, coords)` detects a bad one. `read_xyz` checks the header count against the atom lines, skipping blank lines with `filter(!isempty ∘ strip, …)`: `∘` composes functions, so `!isempty ∘ strip` means "strip, then test non-empty" (Module 13).

**The Hill formula.** Element counts are accumulated with `get(counts, key, 0) + 1`, the standard counting idiom. Carbon and hydrogen go first when carbon is present, then the remaining elements in alphabetical order; the formula is built in an `IOBuffer`, printing each count only if it is greater than 1.

**Physics.** The molar mass is a sum over atoms; the centre of mass weights each coordinate by the atomic mass. Bonds use a common heuristic: two atoms are bonded if their distance is within 15 % of the sum of their covalent radii. For ethanol this finds the C–C (1.51 Å), C–O (1.43 Å), O–H and five C–H bonds: eight bonds for nine atoms, a tree, as expected for an acyclic molecule.

**Output.** `@printf` aligns the report; `centre_of_mass(atoms)...` splats the returned tuple into three arguments. Try breaking the input (delete a coordinate, change the count to 10, write `Xx` as an element) to see each error message.
:::
