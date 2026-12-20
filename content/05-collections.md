---
title: "Collections: Arrays, Tuples, Dictionaries and Sets"
part: Part I · Foundations
focus: ★★★ Core
time: 9 h
summary: Vectors and their element types (concrete, abstract and Any), creating, growing and shrinking them (push!, append!, insert!, deleteat!); indexing, slicing and searching; sorting, sortperm and partialsort; comprehensions, filters and generators; tuples and named tuples, destructuring; dictionaries (get, get!, haskey, iteration, counting) and what can be a key; sets and set algebra; ranges and lazy iterators (zip, enumerate, Iterators.product, take, partition, flatten); choosing the right collection by the cost of its operations; the fill aliasing trap. Project: grouping and analysing resistance measurements to find superconducting transition temperatures.
---

Almost every program stores many values and processes them together. Julia's built-in collections are the **array** (ordered, indexed by position, mutable), the **tuple** (ordered, fixed, immutable, can mix types), the **dictionary** (maps keys to values) and the **set** (unordered unique values). All of them are *iterable*: the same `for` loops, comprehensions, `sum`, `map`, `filter` and `sort` work on all of them. This module covers one-dimensional arrays (vectors); Module 6 covers multidimensional arrays, broadcasting and views.

## 5.1 Vectors

A **vector** is a one-dimensional array: an ordered, resizable sequence of values of one **element type**, stored contiguously in memory.

```julia
v = [3, 1, 4, 1, 5]                    # Vector{Int64}
w = [1.5, 2, 3]                        # elements promoted to a common type: Vector{Float64}
u = Float64[]                          # an empty vector with a given element type
z = zeros(3)                           # three Float64 zeros
o = ones(Int, 4)                       # four Int ones
f = fill(7.5, 3)                       # three copies of a value
r = collect(1:2:9)                     # materialise a range
s = Vector{String}(undef, 2)           # uninitialised storage for 2 strings (#undef until assigned)
println(v, " ", eltype(v))
println(w, " ", eltype(w))
println(u, " ", z, " ", o, " ", f, " ", r)
println(typeof([1, "two", 3.0]))       # no common type: Vector{Any}
println(length(v), " ", first(v), " ", last(v), " ", 4 in v, " ", isempty(u))
```

The element type matters: a `Vector{Float64}` stores the numbers themselves, packed side by side, and code that processes it is compiled for `Float64`. A `Vector{Any}` stores *pointers* to boxed values of unknown type, and code that uses it must check each element's type at run time. Prefer concretely typed vectors; when creating an empty one you will fill later, give the type: `Float64[]`, `String[]`, `Vector{Tuple{Int,Int}}()`.

### Growing and shrinking

```julia
v = [10, 20, 30]
push!(v, 40)                 # append one element at the end
pushfirst!(v, 0)             # insert at the front (O(n))
append!(v, [50, 60])         # append all elements of another collection
insert!(v, 3, 15)            # insert 15 at position 3, shifting the rest
println(v)
x = pop!(v)                  # remove and return the last element
y = popfirst!(v)             # remove and return the first element
deleteat!(v, 2)              # remove the element at position 2
println(x, " ", y, " ", v)
filter!(isodd ∘ (x -> x ÷ 10), v)   # keep elements whose tens digit is odd (in place)
println(v)
empty!(v)
println(v, " ", length(v))
```

`push!` and `pop!` at the end are amortised O(1) (Julia over-allocates capacity, like C++'s `std::vector`), so a vector is also an efficient **stack**. Operations at the front or in the middle shift elements and cost O(n). `sizehint!(v, n)` reserves capacity in advance when you know the final size.

### Indexing and slicing

```julia
v = [10, 20, 30, 40, 50, 60]
println(v[1], " ", v[end], " ", v[end-1])
println(v[2:4], " ", v[1:2:end], " ", v[end:-1:1])   # ranges select several elements
println(v[[1, 3, 6]])                                 # a vector of indices
println(v[v .> 25])                                   # a Bool mask (logical indexing)
s = v[2:3]                   # slicing COPIES by default…
s[1] = -1
println(v)                   # …so v is unchanged (Module 6: views avoid the copy)
v[2:3] = [200, 300]          # assign to a range of positions
v[end] = 0
println(v)
```

`v .> 25` compares every element with 25, giving a vector of `Bool`s (the dot is **broadcasting**, Module 6), and indexing with it keeps the elements where it is `true`. Note that **a slice `v[a:b]` is a copy**; Module 6 shows how to take a **view** that shares memory instead, which matters for performance.

### Searching and sorting

```julia
v = [31, 4, 15, 92, 65, 35, 89, 79]
println(maximum(v), " at ", argmax(v), "; min ", minimum(v), " at ", argmin(v))
println(findfirst(>(50), v), " ", findall(iseven, v), " ", count(<(40), v))
println(sort(v), " ", sort(v; rev=true))
p = sortperm(v)              # the permutation that sorts v
println(p, " → ", v[p])
names = ["carbon", "Fe", "he", "Oxygen"]
println(sort(names), " ", sort(names; by=lowercase), " ", sort(names; by=length))
println(partialsort(v, 1:3))  # the 3 smallest, without sorting everything
println(unique([3, 1, 3, 2, 1]), " ", reverse(v), " ", sum(v), " ", extrema(v))
println(searchsortedfirst(sort(v), 50))   # binary search in a sorted vector
```

- `>(50)` is a **partially applied** comparison: the function `x -> x > 50`. `findfirst`, `findall`, `count`, `filter` and many others accept such a predicate.
- `sort` accepts `by=` (sort by a derived key), `rev=true`, and `lt=` (a custom comparison). `sort!` sorts in place.
- `sortperm` returns the *indices* that sort the vector, used to sort one array by the values of another: `names[sortperm(masses)]`.

:::quiz single
After `v = [5, 3, 8]; w = v; push!(w, 1); s = v[1:2]; s[1] = 0`, what is `v`?
- [ ] `[5, 3, 8]`
- [x] `[5, 3, 8, 1]`
- [ ] `[0, 3, 8, 1]`
- [ ] `[0, 3, 8]`
> `w = v` binds a second name to the same vector, so `push!(w, 1)` appends to `v`'s array as well. `v[1:2]` is a **copy**, so changing `s[1]` doesn't affect `v`.
:::

## 5.2 Comprehensions and generators

A **comprehension** builds an array from an expression evaluated over one or more iterators, optionally filtered:

```julia
squares = [k^2 for k in 1:6]
evens = [k for k in 1:20 if k % 4 == 0]
pairs_ = [(i, j) for i in 1:3 for j in i:3]          # nested: j depends on i
table = [i * j for i in 1:3, j in 1:4]               # a comma gives a 2-D array (a matrix)
println(squares, " ", evens)
println(pairs_)
println(table)
lengths = Dict(w => length(w) for w in ["a", "bb", "ccc"])   # also for dictionaries
println(lengths)
```

With parentheses instead of brackets you get a **generator**: an object that produces the values one at a time, on demand, without building an array. Pass generators to functions that consume a sequence:

```julia
println(sum(1 / k^2 for k in 1:100_000), " vs π²/6 = ", π^2 / 6)
println(maximum(length(w) for w in split("the quick brown fox")))
println(any(x -> x > 3, [1, 2, 5]), " ", all(iseven(k) for k in 2:2:10))
g = (k^3 for k in 1:4)
println(typeof(g) <: Base.Generator, " ", collect(g))
```

`sum(f(x) for x in xs)` (or `sum(f, xs)`) allocates no temporary array, which matters when the sequence is long. Use a comprehension when you need to keep the values, and a generator when you only consume them once.

## 5.3 Tuples and named tuples

A **tuple** is an immutable, fixed-length, ordered collection whose elements may have different types. Tuples are how functions return several values, and the type records each element's type:

```julia
t = (1, "two", 3.0)
println(t[2], " ", length(t), " ", typeof(t))
a, b, c = t                          # destructuring
println(a + c)
x, y = 10, 20
x, y = y, x                          # swap via a tuple
println(x, " ", y)
first_, rest... = (1, 2, 3, 4)       # "slurp" the rest into a tuple
println(first_, " ", rest)
single = (42,)                       # a one-element tuple needs a trailing comma
println(typeof(single), " ", typeof((42)))
```

A **named tuple** gives each element a name. It is the lightweight way to return a record or pass a group of options:

```julia
p = (name = "Fe", Z = 26, mass = 55.845)
println(p.name, " ", p[2], " ", p.mass, " ", keys(p))
println(typeof(p))
stats(v) = (mean = sum(v) / length(v), lo = minimum(v), hi = maximum(v))
s = stats([2.0, 4.0, 9.0])
println(s, " → mean = ", s.mean)
(; mean, hi) = s                     # destructure by name (Julia 1.7+)
println(mean, " ", hi)
q = merge(p, (mass = 55.85, phase = :solid))   # a new named tuple with updated/added fields
println(q)
```

Tuples (named or not) are immutable and their types are fully known, so the compiler can keep them in registers instead of memory: returning a tuple from a function costs nothing. They are not for large or growing data (use vectors), and their length is part of their type.

```julia error
t = (1, 2, 3)
t[1] = 10
```

## 5.4 Dictionaries

A **dictionary** (`Dict`) maps keys to values, with O(1) average lookup by key. Keys are usually strings, symbols, numbers or tuples.

```julia
masses = Dict("H" => 1.008, "C" => 12.011, "O" => 15.999)   # key => value pairs
println(masses["C"], " ", length(masses), " ", typeof(masses))
masses["N"] = 14.007                     # add (or overwrite) an entry
println(haskey(masses, "N"), " ", "Fe" in keys(masses))
println(get(masses, "Fe", NaN))          # default when the key is missing
delete!(masses, "O")
for (el, m) in masses                    # iterate over key => value pairs
    println(el, " → ", m)
end
println(sort(collect(keys(masses))), " ", sum(values(masses)))
```

```julia error
masses = Dict("H" => 1.008)
println(masses["He"])
```

- `d[key]` throws a `KeyError` if the key is missing; `get(d, key, default)` returns the default instead, and `get!(d, key, default)` also *stores* the default.
- **Iteration order is not defined**: a `Dict` is a hash table. Sort the keys when you need a stable order (the package OrderedCollections.jl provides an insertion-ordered `OrderedDict`).
- Give the types when creating an empty dictionary: `Dict{String,Int}()`.

The most common dictionary idioms are counting and grouping:

```julia
words = split("the cat and the hat and the bat")
counts = Dict{String,Int}()
for w in words
    counts[w] = get(counts, w, 0) + 1            # count occurrences
end
println(sort(collect(counts); by = p -> (-p.second, p.first)))   # by count, then alphabetically

groups = Dict{Int,Vector{String}}()
for w in unique(words)
    push!(get!(groups, length(w), String[]), w)  # get! creates the vector the first time
end
for len in sort(collect(keys(groups)))
    println(len, " letters: ", groups[len])
end
```

`get!(groups, key, String[])` returns the existing vector for `key`, or inserts and returns a new empty one, so the `push!` always has a vector to push into. Each entry of a dictionary is a `Pair`, written `key => value`, with fields `.first` and `.second`.

:::note What can be a key
A key's hash must not change while it is in the dictionary. Immutable values (numbers, strings, symbols, tuples of these) are safe. A mutable value such as a `Vector` *can* be used as a key, but if you modify it afterwards the dictionary can no longer find it. Use tuples for compound keys: `Dict((i, j) => value …)`.
:::

## 5.5 Sets

A **`Set`** holds unique values with O(1) membership tests, and supports the usual set algebra:

```julia
a = Set([1, 2, 3, 4])
b = Set([3, 4, 5])
println(3 in a, " ", 7 ∈ a, " ", 7 ∉ a)          # ∈ is \in<Tab>, ∉ is \notin<Tab>
println(union(a, b), " ", a ∩ b, " ", setdiff(a, b), " ", symdiff(a, b))
println(Set([1, 2]) ⊆ a, " ", issubset(b, a))
push!(a, 2)                                      # already present: no change
println(length(a))
letters = Set("mississippi")                     # any iterable: here, the characters
println(sort(collect(letters)))
println(intersect(Set(split("a b c d")), Set(split("c d e"))))
```

Union, intersection and difference also work directly on vectors (`union([1,2],[2,3])`, `intersect`, `setdiff`), returning vectors and keeping the order of first appearance.

## 5.6 Choosing a collection

| Collection | Ordered | Mutable | Lookup by | `x in c` | Typical use |
|---|---|---|---|---|---|
| `Vector{T}` | yes | yes | position, O(1) | O(n) | sequences, numerical data, stacks |
| `Tuple` | yes | no | position, O(1) | O(n) | small fixed groups, return values |
| `NamedTuple` | yes | no | name, O(1) | — | small records, options |
| `Dict{K,V}` | no | yes | key, O(1) | O(1) by key | lookup tables, counting, grouping |
| `Set{T}` | no | yes | — | O(1) | membership, uniqueness, set algebra |
| range `a:s:b` | yes | no | position, O(1) | O(1) | index sequences, regular grids |

The membership row makes a large practical difference:

```julia
function count_hits(haystack, needles)
    n = 0
    for x in needles
        n += x in haystack
    end
    return n
end
data = collect(1:2:200_000)          # 100 000 odd numbers
queries = collect(1:10_000)
count_hits(data, 1:2); count_hits(Set(data), 1:2)   # compile both
tv = @elapsed hv = count_hits(data, queries)
st = Set(data)
ts = @elapsed hs = count_hits(st, queries)
println("Vector: $hv hits in $(round(tv; digits=3)) s;  Set: $hs hits in $(round(ts * 1000; digits=3)) ms")
println(10_001 in 1:2:200_000)       # ranges compute membership arithmetically
```

`x in vector` scans the elements one by one; `x in set` hashes `x` and looks in one bucket. For 10 000 queries against 100 000 elements that is the difference between about a billion comparisons and ten thousand hash lookups. (`n += x in haystack` adds a `Bool`, which counts as 0 or 1.)

### The fill trap

`fill(x, n)` puts the **same object** `x` in every position. For immutable values that is fine; for a mutable value such as an empty vector, all `n` entries are one shared vector:

:::mem fill(Int[], 3) makes three references to ONE vector; a comprehension makes three vectors
```julia
rows = fill(Int[], 3)
push!(rows[1], 5)
good = [Int[] for _ in 1:3]
push!(good[1], 5)
```
@ 1 | fill evaluates Int[] once and stores that one vector three times
stack Main
  rows : Vector{Vector{Int64}} -> #r
heap
  #r : Vector{Vector{Int64}} = ->#e | ->#e | ->#e *
  #e : Vector{Int64} = (empty) *
@ 2 | pushing into rows[1] modifies the shared vector: every row appears to change
stack Main
  rows : Vector{Vector{Int64}} -> #r
heap
  #r : Vector{Vector{Int64}} = ->#e | ->#e | ->#e
  #e : Vector{Int64} = 5 *
@ 3 | a comprehension evaluates Int[] once per element: three independent vectors
stack Main
  rows : Vector{Vector{Int64}} -> #r
  good : Vector{Vector{Int64}} -> #g *
heap
  #r : Vector{Vector{Int64}} = ->#e | ->#e | ->#e
  #e : Vector{Int64} = 5
  #g : Vector{Vector{Int64}} = ->#g1 | ->#g2 | ->#g3 *
  #g1 : Vector{Int64} = (empty) *
  #g2 : Vector{Int64} = (empty) *
  #g3 : Vector{Int64} = (empty) *
@ 4 | only good[1] changes
stack Main
  rows : Vector{Vector{Int64}} -> #r
  good : Vector{Vector{Int64}} -> #g
heap
  #r : Vector{Vector{Int64}} = ->#e | ->#e | ->#e
  #e : Vector{Int64} = 5
  #g : Vector{Vector{Int64}} = ->#g1 | ->#g2 | ->#g3
  #g1 : Vector{Int64} = 5 *
  #g2 : Vector{Int64} = (empty)
  #g3 : Vector{Int64} = (empty)
:::

```julia
rows = fill(Int[], 3)
push!(rows[1], 5)
println(rows)                           # [[5], [5], [5]]: one vector, three references
println(rows[1] === rows[2])
good = [Int[] for _ in 1:3]
push!(good[1], 5)
println(good)                           # [[5], [], []]
```

## 5.7 Iterators

Many functions in `Base.Iterators` produce **lazy** sequences that combine with loops, comprehensions and collectors without allocating:

```julia
using Base.Iterators: take, drop, partition, product, flatten, cycle, countfrom

println(collect(take(countfrom(10, 5), 4)))          # 10, 15, 20, 25
println(collect(partition(1:10, 3)))                 # chunks of 3
println(collect(product(1:2, "ab")))                 # all combinations (a 2-D array of tuples)
println(collect(flatten([[1, 2], [3], [4, 5]])))
println(collect(take(cycle([:r, :g, :b]), 7)))
for (k, (x, y)) in enumerate(zip([1, 2, 3], "xyz"))
    print(k, ":", x, y, " ")
end
println()
println(collect(Iterators.filter(isodd, 1:10)), " ", collect(Iterators.map(abs2, -2:2)))
println(sum(take(Iterators.map(k -> 1 / 2^k, countfrom(0)), 50)))   # an infinite sequence, truncated
```

`countfrom` and `cycle` are **infinite**; `take` cuts them to a finite length. Because each step is computed on demand, chains of iterators process large or infinite sequences in constant memory. Module 10 shows how to make your own types iterable, so that they work with all of this.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] `x in v` for a `Vector` checks the elements one by one
- [x] `fill([0], 3)` creates a vector whose three elements are the same array
- [ ] iterating over a `Dict` visits keys in insertion order
- [x] `(a = 1, b = 2.0)` is a `NamedTuple` and cannot be modified
- [ ] `v[2:5]` returns a view that shares memory with `v`
> Membership in a vector is a linear scan (use a `Set` for repeated lookups). `fill` stores one object repeatedly. `Dict` order is unspecified. Named tuples are immutable (use `merge` to make an updated copy). Slicing with `v[2:5]` copies; `view(v, 2:5)` or `@view v[2:5]` shares memory (Module 6).
:::

## Exercises

:::exercise Word statistics
Write two functions:

- `word_counts(text)` returns a `Dict{String,Int}` mapping each word to its number of occurrences. A word is a maximal run of letters (use `eachmatch(r"\p{L}+", text)`, or split on non-letters), compared case-insensitively and stored in lowercase.
- `top_words(counts, n)` returns the `n` most frequent words as a `Vector` of `word => count` pairs, sorted by decreasing count and, for equal counts, alphabetically. If there are fewer than `n` words, return all of them.

```julia starter
word_counts(text) = Dict{String,Int}()
top_words(counts, n) = collect(counts)
```

```julia solution
function word_counts(text)
    counts = Dict{String,Int}()
    for m in eachmatch(r"\p{L}+", text)
        w = lowercase(m.match)
        counts[w] = get(counts, w, 0) + 1
    end
    return counts
end

function top_words(counts, n)
    sorted = sort(collect(counts); by = p -> (-p.second, p.first))
    return sorted[1:min(n, length(sorted))]
end
```

```julia tests
c = word_counts("The cat and the hat. THE END, and the bat!")
@check c isa Dict{String,Int}
@check_eq c["the"] 4
@check_eq c["and"] 2
@check_eq c["end"] 1
@check_eq length(c) 6
@check !haskey(c, "The")
@check_eq top_words(c, 3) ["the" => 4, "and" => 2, "bat" => 1]
@check_eq top_words(word_counts("b a c b"), 10) ["b" => 2, "a" => 1, "c" => 1]
@check_eq word_counts("Ça va? ça VA!")["ça"] 2
@check_eq top_words(word_counts(""), 5) Pair{String,Int}[]
check_done()
```

**Line by line.** `eachmatch(r"\p{L}+", text)` yields every maximal run of Unicode letters, so punctuation and digits separate words and accented words stay whole. `lowercase` makes "The", "the" and "THE" the same key. The counting idiom `get(d, k, 0) + 1` handles first occurrences. `collect(counts)` turns the dictionary into a vector of `Pair`s, which `sort` orders by the key `(-count, word)`: tuples compare lexicographically, so the negated count sorts descending and ties fall back to alphabetical order. Slicing to `min(n, length(sorted))` handles short inputs, and for an empty text the result is an empty `Vector{Pair{String,Int}}`, which compares equal to `Pair{String,Int}[]`.
:::

:::exercise Anagram groups
Write `anagram_groups(words)` that returns the groups of words that are anagrams of each other (the same letters in a different order), ignoring case. Return a `Vector{Vector{String}}` containing only groups with **at least two** words; inside each group keep the words in their original order of appearance, and order the groups by their first word's position in the input. Duplicate words (the same word twice, ignoring case) count only once.

Hint: two words are anagrams exactly when their sorted lowercase letters are equal, so `sort(collect(lowercase(w)))` is a good dictionary key.

```julia starter
anagram_groups(words) = [collect(words)]
```

```julia solution
function anagram_groups(words)
    groups = Dict{Vector{Char},Vector{String}}()
    order = Vector{Char}[]                      # keys in order of first appearance
    seen = Set{String}()
    for w in words
        lw = lowercase(w)
        lw in seen && continue
        push!(seen, lw)
        key = sort(collect(lw))
        if !haskey(groups, key)
            groups[key] = String[]
            push!(order, key)
        end
        push!(groups[key], w)
    end
    return [groups[k] for k in order if length(groups[k]) >= 2]
end
```

```julia tests
ws = ["listen", "google", "Silent", "enlist", "banana", "inlets", "gogole", "cat", "act", "tac", "dog"]
g = anagram_groups(ws)
@check_eq g [["listen", "Silent", "enlist", "inlets"], ["google", "gogole"], ["cat", "act", "tac"]]
@check_eq anagram_groups(["abc", "def"]) Vector{String}[]
@check_eq anagram_groups(["Tea", "eat", "tea", "ATE"]) [["Tea", "eat", "ATE"]]
@check g isa Vector{Vector{String}}
check_done()
```

**Line by line.** The dictionary maps a **canonical key** (the sorted letters, a `Vector{Char}`) to the words with those letters; every anagram has the same key. A vector key is safe here because it is never modified after insertion. Dictionaries have no order, so the keys are also recorded in `order` the first time they are seen, which reproduces the required ordering of the groups. The `seen` set skips case-insensitive duplicates in O(1) each. The final comprehension keeps groups with at least two words. Sorting each word costs O(k log k) for k letters, so the whole function is O(n · k log k), compared with O(n²) for comparing every pair of words.
:::

## Challenge questions

**1.** Why is `[1, 2.5]` a `Vector{Float64}` but `[1, "a"]` a `Vector{Any}`? What does the difference cost?

:::answer Answer
An array literal promotes its elements to a common type when one exists: `Int` and `Float64` promote to `Float64` (Module 2), so the integer is converted and stored as 1.0. `Int` and `String` have no common concrete type, so the element type becomes `Any`. A `Vector{Float64}` stores 8-byte numbers contiguously and loops over it compile to tight machine code (and can use SIMD); a `Vector{Any}` stores pointers to separately allocated boxed values, each access must load the pointer, inspect the type and dispatch dynamically, and memory locality is poor: typically 10–100× slower for numeric work.
:::

**2.** A function deduplicates a vector of a million IDs with `result = []; for x in v; x in result || push!(result, x); end`. Find two performance problems and fix them.

:::answer Answer
First, `x in result` is a linear scan, so the loop is O(n²): up to 5 × 10¹¹ comparisons. Use a `Set` for membership (`seen = Set{eltype(v)}()`), or simply `unique(v)`, which does exactly this with a hash set and preserves the order of first appearance. Second, `result = []` is a `Vector{Any}`, so every element is boxed and later code using `result` is slow; create it as `eltype(v)[]` or `similar(v, 0)`.
:::

**3.** Why can a `Dict` iterate in a different order after you insert one more key, even though no existing key changed?

:::answer Answer
A `Dict` is a hash table: entries live in slots determined by their hash modulo the table size, and iteration walks the slots in storage order. When the number of entries crosses a load threshold, the table is **rehashed** into a larger array, every entry moves to a new slot, and the iteration order changes completely. Any code that relies on `Dict` order is therefore fragile; sort the keys, or use an ordered dictionary.
:::

## Module project: finding superconducting transitions

**Goal.** A lab measures the electrical resistance of several samples while cooling them. The data arrive as lines `sample,temperature_K,resistance_ohm` in no particular order, with occasional bad lines. Write a program that reads the data from standard input and:

1. parses the lines into named tuples, skipping comments (`#`) and reporting (but not stopping at) malformed lines;
2. groups the measurements by sample in a dictionary, each group sorted by temperature;
3. computes per-sample statistics: number of points, temperature range, and the **normal-state resistance** R_N (the mean of the resistances in the warmest 20 % of the points);
4. finds the **critical temperature** T_c as the temperature where the resistance crosses 50 % of R_N, by linear interpolation between the two neighbouring points, or reports "no transition";
5. prints a table sorted by T_c (highest first), followed by the samples without a transition.

:::answer Full solution with line-by-line explanation
```julia
using Printf

const Measurement = @NamedTuple{sample::String, T::Float64, R::Float64}

function parse_line(line, lineno)
    fields = strip.(split(line, ','))
    length(fields) == 3 || return nothing, "line $lineno: expected 3 fields, got $(length(fields))"
    T = tryparse(Float64, fields[2])
    R = tryparse(Float64, fields[3])
    (T === nothing || R === nothing) && return nothing, "line $lineno: bad number in $(repr(line))"
    T > 0 && R >= 0 || return nothing, "line $lineno: unphysical values T=$T, R=$R"
    return (sample = String(fields[1]), T = T, R = R), nothing
end

function read_measurements(io)
    data = Measurement[]
    problems = String[]
    for (lineno, line) in enumerate(eachline(io))
        s = strip(line)
        (isempty(s) || startswith(s, '#')) && continue
        m, problem = parse_line(s, lineno)
        m === nothing ? push!(problems, problem) : push!(data, m)
    end
    return data, problems
end

function group_by_sample(data)
    groups = Dict{String,Vector{Measurement}}()
    for m in data
        push!(get!(groups, m.sample, Measurement[]), m)
    end
    for v in values(groups)
        sort!(v; by = m -> m.T)
    end
    return groups
end

function normal_resistance(ms)
    k = max(1, round(Int, 0.2 * length(ms)))
    warm = ms[end-k+1:end]                     # sorted by T, so the warmest are at the end
    return sum(m.R for m in warm) / k
end

function critical_temperature(ms, RN)
    half = RN / 2
    for i in length(ms):-1:2                   # walk down from the warm end
        hi, lo = ms[i], ms[i-1]
        if hi.R >= half && lo.R < half         # the crossing lies between lo and hi
            t = (half - lo.R) / (hi.R - lo.R)
            return lo.T + t * (hi.T - lo.T)
        end
    end
    return nothing
end

function analyse(groups)
    results = []
    for (name, ms) in groups
        RN = normal_resistance(ms)
        Tc = critical_temperature(ms, RN)
        push!(results, (name = name, n = length(ms), Tmin = ms[1].T, Tmax = ms[end].T, RN = RN, Tc = Tc))
    end
    return results
end

data, problems = read_measurements(stdin)
foreach(p -> println("warning: ", p), problems)
results = analyse(group_by_sample(data))

with_tc = sort(filter(r -> r.Tc !== nothing, results); by = r -> r.Tc, rev = true)
without = sort(filter(r -> r.Tc === nothing, results); by = r -> r.name)

println()
@printf("%-10s %4s %14s %10s %8s\n", "sample", "n", "T range (K)", "R_N (Ω)", "T_c (K)")
for r in with_tc
    @printf("%-10s %4d %6.1f – %5.1f %10.4f %8.2f\n", r.name, r.n, r.Tmin, r.Tmax, r.RN, r.Tc)
end
for r in without
    @printf("%-10s %4d %6.1f – %5.1f %10.4f %8s\n", r.name, r.n, r.Tmin, r.Tmax, r.RN, "none")
end
println("\n$(length(data)) measurements, $(length(results)) samples, $(length(problems)) bad lines")
```
```stdin
# sample, T (K), R (ohm)
Nb,12.0,0.0821
Pb,10.0,0.0402
Nb,10.0,0.0820
Cu,4.0,0.0105
Nb,9.6,0.0790
Nb,9.2,0.0012
Pb,7.4,0.0399
Nb,8.0,0.0000
Pb,7.0,0.0003
Cu,20.0,0.0131
Pb,7.2,0.0270
Nb,15.0,0.0822
Cu,10.0,0.0112
Pb,12.0,0.0403
Pb,6.0,0.0000
Cu,30.0,0.0170
Nb,9.4,0.0310
oops this is not data
Pb,8.0,abc
Cu,2.0,0.0104
YBCO,95.0,1.210
YBCO,92.0,1.150
YBCO,90.0,0.402
YBCO,88.0,0.003
YBCO,110.0,1.300
YBCO,150.0,1.620
Al,-3.0,0.1
```

**A named-tuple type.** `@NamedTuple{sample::String, T::Float64, R::Float64}` writes the type of a named tuple with these fields; `const Measurement = …` gives it a name, so `Measurement[]` is an empty, concretely typed vector of measurements. (Module 7 introduces `struct`, the usual way to define record types; a named tuple is the lightweight alternative.)

**Parsing that reports instead of failing.** `parse_line` returns *two* values: the measurement (or `nothing`) and a problem description (or `nothing`). The caller collects all problems and prints them, so one bad line doesn't lose a whole night of measurements. Physical sanity checks (`T > 0`, `R >= 0`) catch the impossible negative temperature for sample `Al`.

**Grouping.** `push!(get!(groups, m.sample, Measurement[]), m)` is the grouping idiom from section 5.4. Each group is then sorted in place by temperature with `sort!(v; by = m -> m.T)`.

**Physics.** Above T_c a metal has a roughly constant normal-state resistance R_N; at T_c it drops to zero. R_N is estimated from the warmest fifth of the points, and T_c is defined, as is common, by the 50 % crossing, found by scanning from the warm end for the first interval where the resistance drops below R_N/2, and interpolating linearly inside it. For niobium this gives about 9.4 K (the literature value is 9.25 K), for lead about 7.15 K (7.19 K) and for YBCO about 91.1 K (around 92 K for optimal doping); the coarse temperature steps limit the accuracy. Copper never superconducts, so it appears in the second list.

**Collections at work.** Results are named tuples collected in a vector; `filter` and `sort` with `by=` and `rev=true` produce the two tables; `foreach` prints the warnings; `@printf` aligns the columns. `results = []` is a `Vector{Any}`, acceptable here because it holds a handful of summary records and nothing performance-critical runs over it.
:::
