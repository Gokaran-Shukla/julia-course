---
title: Arrays in Depth
part: Part I · Foundations
focus: ★★★ Core
time: 8 h
summary: Matrices and N-dimensional arrays (literals, zeros, rand, reshape, cat); size, axes and ndims; column-major storage and why loop order matters; linear and Cartesian indexing; slicing rules (which dimensions are dropped), logical indexing and end; copies versus views (@view, @views) and aliasing; broadcasting with the dot syntax, shape expansion, @. and loop fusion, in-place .=, Ref to protect arguments; reductions along dimensions, eachcol, eachrow and mapslices; transpose, adjoint and permutedims; preallocation and in-place updates; the AbstractArray family (ranges, BitArray, SubArray, lazy transposes). Project: heat diffusion on a 2-D plate with an explicit finite-difference scheme.
---

Arrays are the heart of scientific Julia. Julia's arrays are **N-dimensional, column-major, 1-based and generic**: the same code works for vectors, matrices and higher-dimensional arrays, for any element type, and for special array types such as ranges and views. Two features make array code both concise and fast: **broadcasting**, which applies any function element-wise with a single dot and fuses whole expressions into one loop, and **views**, which let you work on parts of an array without copying them.

## 6.1 Matrices and N-dimensional arrays

```julia
A = [1 2 3; 4 5 6]                 # spaces separate columns, semicolons separate rows
println(A, "  ", typeof(A), "  ", size(A), "  ", ndims(A), "  ", length(A))
B = zeros(2, 3)                    # Float64 zeros
C = rand(2, 2)                     # uniform random numbers in [0, 1)
I3 = [i == j ? 1.0 : 0.0 for i in 1:3, j in 1:3]   # a 2-D comprehension
T = reshape(1:24, 2, 3, 4)         # a 3-D array (here a reshaped range)
println(size(T), " ", T[2, 3, 4], " ", axes(A))
println(hcat([1, 2], [3, 4]), "  ", vcat([1, 2], [3]), "  ", [A; 7 8 9])
display(A)                         # the pretty matrix layout you see in the REPL
display(I3)
```

- `Matrix{T}` is just `Array{T,2}` and `Vector{T}` is `Array{T,1}`: one array type with the number of dimensions as a parameter.
- `size(A)` gives the extent of every dimension, `size(A, 1)` the number of rows; `axes(A, d)` gives the valid indices (`1:size(A, d)` for ordinary arrays). Write loops with `axes` and `eachindex` so they work for any array.
- `[a b]` concatenates horizontally (`hcat`), `[a; b]` vertically (`vcat`).

### Column-major storage

Memory is one-dimensional, so a matrix must be laid out in some order. Julia, like Fortran, MATLAB and R, stores arrays **column by column**: `A[1,1], A[2,1], …, A[m,1], A[1,2], …`. The *first* index varies fastest. Step through the widget to see the order in which two loop nests visit memory:

:::widget colmajor m=4 n=5
:::

```julia
A = [1 2 3; 4 5 6]
println(vec(A))                   # the elements in memory order: 1 4 2 5 3 6
println(A[3], " ", A[end])        # linear indexing follows memory order
for I in CartesianIndices(A)       # all (i, j) index pairs, first index fastest
    print(Tuple(I), "→", A[I], " ")
end
println()
println(LinearIndices(A))          # which linear index each position has
```

The consequence for performance: **make the first index the innermost loop**. Then consecutive iterations touch neighbouring memory addresses, which the processor caches and prefetches; the other order jumps a whole column ahead at every step.

```julia
function sum_cols_inner(A)          # j outer, i inner: walks memory in order
    s = 0.0
    for j in axes(A, 2), i in axes(A, 1)
        s += A[i, j]
    end
    return s
end
function sum_rows_inner(A)          # i outer, j inner: jumps size(A, 1) elements every step
    s = 0.0
    for i in axes(A, 1), j in axes(A, 2)
        s += A[i, j]
    end
    return s
end
A = rand(3000, 3000)
sum_cols_inner(A); sum_rows_inner(A)
t1 = @elapsed sum_cols_inner(A)
t2 = @elapsed sum_rows_inner(A)
println("first index inner: $(round(t1 * 1000; digits=1)) ms;  last index inner: $(round(t2 * 1000; digits=1)) ms")
```

The difference is typically 3 to 10 times, entirely due to memory access patterns. When in doubt, iterate with `eachindex(A)`, which always visits elements in memory order. (NumPy and C use row-major order, so code ported from them often has its loops the wrong way round.)

## 6.2 Indexing and slicing

Each index can be an integer, a range, `:` (the whole dimension), a vector of indices, or a Boolean mask. The rule for the shape of the result is simple: **dimensions indexed by an integer are dropped; all others are kept.** Try expressions in the widget:

:::widget slicer expr=b[2:5, 1:2:6]
:::

```julia
A = reshape(1:20, 4, 5) |> collect     # |> pipes a value into a function
display(A)
println(A[2, 3], "  ", A[end, end], "  ", A[begin, end])
println(A[2, :], " is a ", typeof(A[2, :]))       # row 2: integer index drops dimension 1
println(A[:, 3], " is a ", typeof(A[:, 3]))       # column 3
println(size(A[2:2, :]), " ", size(A[[2], :]))    # ranges and vectors keep the dimension
println(A[1:2:end, [1, 5]])
println(A[A .> 15])                               # logical indexing returns a vector
A[1, :] .= 0                                      # assign to a whole row
A[:, end] = 100:100:400
display(A)
```

Note `A[1, :] .= 0` with a dot: it assigns 0 to every element of the row. Without the dot, `A[1, :] = 0` is an error, because a row can't be set to a single number; `A[:, end] = 100:100:400` assigns a collection of the right length to a column.

## 6.3 Views

Indexing with ranges **copies** the selected elements into a new array. That is safe, but for large arrays the copying costs time and memory. A **view** is a lightweight object that refers to part of an existing array without copying it:

```julia
A = collect(reshape(1.0:12.0, 3, 4))
col = view(A, :, 2)              # a view of column 2
row = @view A[1, :]              # the same with the @view macro
println(typeof(col))
col[1] = -1.0                    # writing through the view changes A
println(A[1, 2], " ", row[2])
copied = A[:, 3]
copied[1] = 999.0                # changing a copy doesn't
println(A[1, 3])
println(sum(@view A[2:3, 2:4]), " ", sum(A[2:3, 2:4]))
```

:::mem A slice copies; a view shares the parent array's memory
```julia
A = [1.0 2.0; 3.0 4.0]
c = A[:, 1]
v = @view A[:, 2]
v[1] = 20.0
c[2] = 30.0
```
@ 1 | A is a 2×2 matrix, stored column by column
stack Main
  A : Matrix{Float64} -> #a *
heap
  #a : Matrix{Float64} (column-major) = 1.0 | 3.0 | 2.0 | 4.0 *
@ 2 | A[:, 1] allocates a new vector and copies column 1 into it
stack Main
  A : Matrix{Float64} -> #a
  c : Vector{Float64} -> #c *
heap
  #a : Matrix{Float64} (column-major) = 1.0 | 3.0 | 2.0 | 4.0
  #c : Vector{Float64} = 1.0 | 3.0 *
@ 3 | @view A[:, 2] creates a small SubArray object that points into A: no copy
stack Main
  A : Matrix{Float64} -> #a
  c : Vector{Float64} -> #c
  v : SubArray -> #a[2] *
heap
  #a : Matrix{Float64} (column-major) = 1.0 | 3.0 | 2.0 | 4.0
  #c : Vector{Float64} = 1.0 | 3.0
@ 4 | v[1] = 20.0 writes into A itself
stack Main
  A : Matrix{Float64} -> #a
  c : Vector{Float64} -> #c
  v : SubArray -> #a[2]
heap
  #a : Matrix{Float64} (column-major) = 1.0 | 3.0 | 20.0 | 4.0 *
  #c : Vector{Float64} = 1.0 | 3.0
@ 5 | c[2] = 30.0 changes only the copy
stack Main
  A : Matrix{Float64} -> #a
  c : Vector{Float64} -> #c
  v : SubArray -> #a[2]
heap
  #a : Matrix{Float64} (column-major) = 1.0 | 3.0 | 20.0 | 4.0
  #c : Vector{Float64} = 1.0 | 30.0 *
:::

The `@views` macro turns *every* slice in an expression or a whole function body into a view, which is the easiest way to avoid copies in numerical code:

```julia
function column_norms_copy(A)
    return [sqrt(sum(abs2, A[:, j])) for j in axes(A, 2)]       # copies each column
end
function column_norms_view(A)
    return @views [sqrt(sum(abs2, A[:, j])) for j in axes(A, 2)]
end
A = rand(1000, 1000)
column_norms_copy(A); column_norms_view(A)
println("copy: ", @allocated(column_norms_copy(A)) ÷ 1024, " KiB allocated")
println("view: ", @allocated(column_norms_view(A)) ÷ 1024, " KiB allocated")
println(column_norms_copy(A) ≈ column_norms_view(A))
```

`@allocated` reports how many bytes an expression allocates. The copying version allocates a new 1000-element column for each of the 1000 columns (about 8 MB); the view version allocates only the result. Views are not always faster (a view of scattered elements can be slower to traverse than a compact copy), but views of contiguous columns, as here, are almost always the right choice. `reshape`, `vec`, `transpose` and `selectdim` also return arrays that share memory with their argument.

:::quiz multi
`A` is a 4×5 matrix. Which expressions return a `Vector`? (Select all that apply.)
- [x] `A[2, :]`
- [x] `A[:, 5]`
- [ ] `A[2:2, :]`
- [x] `A[A .> 0]`
- [ ] `A[:, [1, 3]]`
> An integer index drops its dimension, so `A[2, :]` and `A[:, 5]` are vectors. `A[2:2, :]` keeps both dimensions (a 1×5 matrix) because `2:2` is a range, and `A[:, [1, 3]]` is a 4×2 matrix. Logical indexing with a Boolean array always returns a vector of the selected elements.
:::

## 6.4 Broadcasting

Putting a dot after a function name or before an operator applies it **element-wise**. This is **broadcasting**, and it works for every function, including your own:

```julia
x = [1.0, 2.0, 3.0]
println(sin.(x))                 # apply sin to each element
println(x .^ 2 .+ 1)             # element-wise power and addition
f(t) = t > 2 ? t : -t
println(f.(x))                   # your own functions broadcast too
println(max.(x, 2.5))            # several arguments: element by element
println([1, 2, 3] .== [1, 5, 3]) # element-wise comparison → Bool vector
println(uppercase.(["ab", "cd"]), " ", length.(["a", "bcd"]))
```

Broadcasting also **expands dimensions**: a dimension of size 1 (or a missing dimension) is stretched to match the other arguments. A column plus a row gives a whole matrix:

```julia
col = [1, 2, 3]                  # 3-element vector (a column)
row = [10 20 30 40]              # 1×4 matrix (a row)
display(col .+ row)              # 3×4 matrix: every combination
display(col .* row)              # an outer product / multiplication table
A = [1.0 2.0; 3.0 4.0]
display(A .- [1, 3])             # subtract a different value from each row
display(A ./ sum(A; dims=1))     # normalise each column to sum 1
```

Sizes must match or be 1 in every dimension; otherwise you get a `DimensionMismatch`:

```julia error
[1, 2, 3] .+ [10, 20]
```

### The @. macro and loop fusion

Writing many dots is tedious; `@.` adds them to every operation and call in an expression. More importantly, Julia **fuses** all the dotted operations in one expression into a **single loop**, without temporary arrays:

```julia
x = range(0, 2π; length=5)
y = @. 3x^2 + sin(x) * exp(-x)     # same as 3 .* x.^2 .+ sin.(x) .* exp.(-x)
println(round.(y; digits=3))

z = similar(y)
@. z = 2y + 1                      # in-place: writes into the existing array z
println(z == 2 .* y .+ 1)

function update_fused!(out, a, b)
    @. out = a * b + sqrt(abs(a))  # one loop over the elements, no temporaries
    return out
end
a, b, out = rand(10^6), rand(10^6), zeros(10^6)
update_fused!(out, a, b)
println("allocated by the fused in-place update: ", @allocated(update_fused!(out, a, b)), " bytes")
println("allocated by a .* b .+ sqrt.(abs.(a)) (new array): ", @allocated(a .* b .+ sqrt.(abs.(a))) ÷ 1024, " KiB")
```

The fused, in-place version allocates nothing: it computes each `out[i]` directly from `a[i]` and `b[i]`. In NumPy, the same expression creates a temporary array for every intermediate operation. **`x .= expr`** (or `@. x = expr`) writes into an existing array; plain **`x = expr`** creates a new array and rebinds the name.

Sometimes an argument should be treated as a single value instead of being broadcast over, for example a vector passed whole to a function. Wrap it in `Ref` (or a one-element tuple):

```julia
data = [1, 5, 9]
queries = [5, 7]
println(in.(queries, Ref(data)))       # "is each query in data?": data is one value
println(findfirst.(isequal.([2, 3]), Ref([1, 2, 3, 2])))
println(string.("item_", 1:3))         # strings broadcast as scalars already
```

:::quiz single
After `x = [1.0, 2.0]; y = x; x .= x .* 10`, what is `y`?
- [ ] `[1.0, 2.0]`
- [x] `[10.0, 20.0]`
- [ ] an error, because `.=` can't assign to `x`
- [ ] `[10.0, 20.0]`, but `x` is now a new array
> `.=` writes into the *existing* array that `x` refers to, and `y` refers to the same array, so it sees the change. With `x = x .* 10` (no dot on the assignment), a new array would be created and bound to `x`, leaving `y` as `[1.0, 2.0]`.
:::

## 6.5 Working with whole arrays

Reductions take a `dims` keyword to reduce along one dimension, keeping it with size 1:

```julia
using Statistics                        # mean, median, std, var, cor, …
A = [1.0 2.0 3.0; 4.0 5.0 6.0]
println(sum(A), " ", sum(A; dims=1), " ", sum(A; dims=2))
println(mean(A; dims=1), " ", maximum(A; dims=2), " ", std(A[:, 1]))
println(vec(mean(A; dims=2)))           # drop the size-1 dimension
println(cumsum([1, 2, 3, 4]), " ", diff([1, 4, 9, 16]), " ", prod(1:5))
for c in eachcol(A)                     # iterate over columns (views)
    print(sum(c), " ")
end
println()
println([maximum(r) for r in eachrow(A)])
println(mapslices(x -> x ./ sum(x), A; dims=1))
```

### Transpose, adjoint and permutedims

```julia
A = [1 2 3; 4 5 6]
println(size(A'), " ", typeof(A'))       # adjoint: a lazy wrapper, no copy
Z = [1+2im 3-im]
println(Z', " ", transpose(Z))            # ' conjugates complex numbers; transpose doesn't
println(permutedims(A))                   # a real, copied transpose (any element type)
x = [1, 2, 3]
println(x' * x, " ", size(x * x'))        # row × column = number; column × row = matrix
B = rand(2, 3, 4)
println(size(permutedims(B, (3, 1, 2))))  # reorder the dimensions of any array
```

`A'` is the **adjoint** (conjugate transpose), the natural operation in linear algebra; for real matrices it is the transpose. Both `A'` and `transpose(A)` return lazy wrappers that share memory, which is why they cost nothing; `permutedims` makes a real copy and works for any element type and any number of dimensions. `x' * x` for vectors is the dot product. Module 19 is all about linear algebra.

## 6.6 Preallocation and in-place updates

In loops that run many times, allocating a new array at every iteration is often the main cost. The remedy is to **allocate once** and **update in place** with `.=`, `!` functions and views:

```julia
function smooth_alloc(x, steps)
    for _ in 1:steps
        x = [x[1]; (x[1:end-2] .+ x[2:end-1] .+ x[3:end]) ./ 3; x[end]]   # new arrays each step
    end
    return x
end

function smooth_inplace!(x, steps)
    tmp = similar(x)
    for _ in 1:steps
        tmp[1], tmp[end] = x[1], x[end]
        @views @. tmp[2:end-1] = (x[1:end-2] + x[2:end-1] + x[3:end]) / 3
        x, tmp = tmp, x                     # swap the two buffers: no copying
    end
    return x
end

x0 = [i < 500 ? 0.0 : 1.0 for i in 1:1000]
r1 = smooth_alloc(copy(x0), 2); r2 = smooth_inplace!(copy(x0), 2)
t1 = @elapsed r1 = smooth_alloc(copy(x0), 2000)
t2 = @elapsed r2 = smooth_inplace!(copy(x0), 2000)
println("allocating: $(round(t1 * 1000; digits=1)) ms;  in place: $(round(t2 * 1000; digits=1)) ms;  same result: $(r1 ≈ r2)")
println("allocations: ", @allocated(smooth_alloc(copy(x0), 100)) ÷ 1024, " KiB vs ",
        @allocated(smooth_inplace!(copy(x0), 100)) ÷ 1024, " KiB")
```

The in-place version allocates one scratch array and then **swaps** the two buffers each step (`x, tmp = tmp, x` swaps the names, not the data). Useful in-place tools: `fill!(A, 0)`, `copyto!(dest, src)`, `A .= B`, `map!(f, out, A)`, `sort!`, `reverse!`, `cumsum!`, and from LinearAlgebra `mul!(C, A, B)` and `ldiv!`.

## 6.7 The AbstractArray family

Many types behave as arrays without being `Array`s. They all share the abstract supertype `AbstractArray{T,N}`, so generic code written for `AbstractArray` (or with no type annotations) works with all of them:

```julia
using LinearAlgebra
r = 1:0.5:3                    # a range: computes elements on demand
b = rand(5) .> 0.5             # a BitVector: one bit per element
v = @view rand(4, 4)[2:3, :]   # a SubArray
t = transpose(rand(2, 3))      # a lazy Transpose
d = Diagonal([1.0, 2.0, 3.0])  # a diagonal matrix stores only the diagonal
for a in (r, b, v, t, d)
    println(rpad(string(nameof(typeof(a))), 12), " isa AbstractArray: ", a isa AbstractArray,
            ", size ", size(a), ", sum ", round(sum(a); digits=3))
end
println(d * [1, 1, 1], " ", sizeof(d.diag), " bytes for a 3×3 diagonal matrix")
println(sum(1:10^12), " computed instantly: ranges know their arithmetic")
```

This is a recurring theme of Julia: functions are written against **abstract interfaces** (here, "something with a size that can be indexed"), and specialised types plug in. Module 10 shows how to write your own array type.

## Exercises

:::exercise Conway's Game of Life
Write `life_step(grid)` that takes a `Matrix{Bool}` and returns the next generation of Conway's Game of Life with **periodic boundaries** (the grid wraps around at the edges). A live cell survives with 2 or 3 live neighbours; a dead cell becomes alive with exactly 3; all other cells are dead in the next generation. Each cell has 8 neighbours. Don't modify the input. Then write `run_life(grid, n)` that applies `n` steps.

Hint: `mod1(i + di, m)` wraps an index into `1:m`.

```julia starter
life_step(grid) = copy(grid)
run_life(grid, n) = grid
```

```julia solution
function life_step(grid::AbstractMatrix{Bool})
    m, n = size(grid)
    new = similar(grid)
    for j in 1:n, i in 1:m                       # column-major loop order
        live = 0
        for dj in -1:1, di in -1:1
            (di == 0 && dj == 0) && continue
            live += grid[mod1(i + di, m), mod1(j + dj, n)]
        end
        new[i, j] = live == 3 || (grid[i, j] && live == 2)
    end
    return new
end

function run_life(grid, n)
    for _ in 1:n
        grid = life_step(grid)
    end
    return grid
end
```

```julia tests
blinker = falses(5, 5); blinker[3, 2:4] .= true
b1 = life_step(blinker)
@check b1[2:4, 3] == trues(3) && count(b1) == 3
@check_eq life_step(b1) blinker
@check_eq blinker[3, 2:4] trues(3)
block = falses(4, 4); block[2:3, 2:3] .= true
@check_eq life_step(block) block
glider = falses(8, 8); glider[1, 2] = glider[2, 3] = glider[3, 1] = glider[3, 2] = glider[3, 3] = true
@check_eq run_life(glider, 32) glider
@check_eq count(run_life(glider, 7)) 5
@check run_life(glider, 4) == circshift(glider, (1, 1))
edge = falses(5, 5); edge[1, 1] = edge[1, 5] = edge[5, 1] = true
@check life_step(edge)[5, 5]
check_done()
```

**Line by line.** `similar(grid)` allocates an uninitialised array of the same type and size for the new generation, so the input is never modified (updating in place would corrupt the neighbour counts of cells not yet visited). The outer loops run `j` outside and `i` inside for column-major order. `mod1(i + di, m)` maps 0 to `m` and `m + 1` to 1, implementing the wrap-around. `live += grid[…]` adds `Bool`s, which count as 0 and 1. The rule fits in one Boolean expression: born with three neighbours, or alive and staying alive with two (three is already covered). A **glider** moves one cell diagonally every 4 generations, so on an 8×8 torus it returns to its starting position after 32 steps: a strong test that the wrap-around is right in both dimensions. `circshift(glider, (1, 1))` shifts the whole pattern one row down and one column right, which is where the glider is after 4 steps. The last test puts three live cells in three corners: through the periodic boundary they are all neighbours of the fourth corner, which is born.
:::

:::exercise Centring data and pairwise distances
A data set of `n` points in `d` dimensions is stored as a `d × n` matrix `X`, one point per **column** (the column-major-friendly layout). Write:

- `center!(X)` subtracts from every point the mean of all points, **in place**, and returns `X`. Afterwards every row of `X` has mean zero.
- `pairwise_distances(X)` returns the `n × n` matrix of Euclidean distances between the points, using views or broadcasting, and is exactly symmetric with zeros on the diagonal.

```julia starter
center!(X) = X
pairwise_distances(X) = zeros(size(X, 2), size(X, 2))
```

```julia solution
function center!(X::AbstractMatrix)
    μ = sum(X; dims=2) ./ size(X, 2)       # d × 1 column of means
    X .-= μ                                # broadcast: subtract from every column
    return X
end

function pairwise_distances(X::AbstractMatrix)
    n = size(X, 2)
    D = zeros(n, n)
    for j in 1:n, i in j+1:n
        d = sqrt(sum(abs2, @view(X[:, i]) .- @view(X[:, j])))
        D[i, j] = D[j, i] = d
    end
    return D
end
```

```julia tests
X = [0.0 3.0 0.0; 0.0 0.0 4.0]
@check_eq pairwise_distances(X) [0.0 3.0 4.0; 3.0 0.0 5.0; 4.0 5.0 0.0]
Y = [1.0 2.0 3.0 6.0; 10.0 20.0 30.0 40.0; -1.0 -1.0 -1.0 -1.0]
Yc = center!(Y)
@check Yc === Y
@check_close sum(Y; dims=2) zeros(3, 1) 1e-12
@check_close Y[:, 4] [3.0, 15.0, 0.0] 1e-12
Z = randn(4, 50)
D = pairwise_distances(Z)
@check D == D'
@check all(iszero, [D[i, i] for i in 1:50])
@check_close D[3, 17] sqrt(sum((Z[:, 3] - Z[:, 17]) .^ 2)) 1e-12
@check pairwise_distances(Z) ≈ pairwise_distances(center!(copy(Z)))
check_done()
```

**Line by line.** `sum(X; dims=2)` sums along the second dimension (across points), giving a `d × 1` matrix; dividing by `n` gives the mean point as a column. `X .-= μ` broadcasts that column against every column of `X` and writes the result back into `X` (the `.=` family modifies in place, so the caller's array is centred and `center!` returns the same object, as `Yc === Y` checks). In `pairwise_distances`, only the lower triangle `i > j` is computed and mirrored with the chained assignment `D[i, j] = D[j, i] = d`, which guarantees exact symmetry and halves the work. `@view(X[:, i])` takes the columns without copying them (the broadcast difference still creates one temporary per pair; a loop over the `d` coordinates would avoid even that). The last test checks a property rather than values: translating all points by the same vector doesn't change their distances.
:::

## Challenge questions

**1.** Why does `x = x .+ 1` inside a function not modify the caller's array, while `x .+= 1` does?

:::answer Answer
`x = x .+ 1` computes a **new** array and rebinds the local name `x` to it; the caller's array is untouched (Module 3: rebinding is invisible to the caller). `x .+= 1` is `x .= x .+ 1`, an in-place broadcast assignment that writes into the existing array object, which the caller also refers to. This is why mutating functions are named with `!` and use `.=`.
:::

**2.** NumPy evaluates `a * b + c` with three arrays by creating a temporary for `a * b`. How does Julia's `@. a * b + c` avoid it, and why can't NumPy easily do the same?

:::answer Answer
In Julia the dots are syntax: the parser sees the whole expression `a .* b .+ c` and turns it into a single `broadcast` call of the fused function `(x, y, z) -> x * y + z`, which the compiler then specialises and inlines into one loop that reads `a[i], b[i], c[i]` and writes the result once. NumPy's operators are ordinary method calls on array objects evaluated one at a time by the Python interpreter, so `a * b` must produce a complete array before `+ c` runs; avoiding the temporaries requires either explicit `out=` arguments or a separate expression compiler such as numexpr or Numba.
:::

**3.** A function receives a matrix and loops `for i in 1:size(A,1), j in 1:size(A,2)`. It is correct but slow on large matrices, and it fails with an OffsetArray. Fix both problems.

:::answer Answer
Swap the loop order so the first index is innermost (`for j in axes(A, 2), i in axes(A, 1)`), which follows column-major memory order, and use `axes` instead of `1:size(A, d)`, so the loop uses the array's actual index ranges (an `OffsetArray` may have indices `0:9` or `-5:5`). If the computation doesn't need `i` and `j` separately, `for I in eachindex(A)` is simpler still and always visits elements in the fastest order.
:::

## Module project: heat diffusion on a plate

**Goal.** Simulate the temperature `u(x, y, t)` of a thin square plate governed by the **heat equation** ∂u/∂t = α (∂²u/∂x² + ∂²u/∂y²) with an explicit finite-difference scheme:

1. Discretise the plate on an `n × n` grid with spacing `h`, and use the five-point Laplacian (u[i+1,j] + u[i-1,j] + u[i,j+1] + u[i,j-1] − 4u[i,j]) / h².
2. Time-step with forward Euler, choosing Δt = 0.2 h²/α, below the stability limit h²/(4α).
3. Start from a cold plate with two hot squares, and **insulating boundaries** (zero heat flux, implemented with "ghost" values equal to the edge values), so that the total heat is conserved.
4. Update in place with two preallocated buffers, views and broadcasting; no allocation inside the time loop.
5. Every few hundred steps, print the time, the total heat (which must stay constant), the maximum temperature, and an ASCII picture of the plate.

:::answer Full solution with line-by-line explanation
```julia
using Printf

function laplacian_step!(unew, u, c)
    n, m = size(u)
    @inbounds for j in 1:m, i in 1:n
        up    = u[max(i - 1, 1), j]          # insulating edges: the ghost value equals the edge value
        down  = u[min(i + 1, n), j]
        left  = u[i, max(j - 1, 1)]
        right = u[i, min(j + 1, m)]
        unew[i, j] = u[i, j] + c * (up + down + left + right - 4u[i, j])
    end
    return unew
end

function render(u; width=40)
    shades = " .:-=+*#%@"
    n, m = size(u)
    lo, hi = extrema(u)
    rows = round.(Int, range(1, n; length=width ÷ 2))
    cols = round.(Int, range(1, m; length=width))
    for i in rows
        line = [shades[1 + round(Int, (length(shades) - 1) * (u[i, j] - lo) / max(hi - lo, eps()))] for j in cols]
        println("  |", String(line), "|")
    end
end

function simulate(; n=80, α=1.0, L=1.0, steps=3000, every=1000)
    h = L / (n - 1)
    Δt = 0.2 * h^2 / α                       # stable: the limit is h²/(4α)
    c = α * Δt / h^2
    u = zeros(n, n)
    @views u[10:25, 10:25] .= 100.0           # a hot square
    @views u[50:70, 45:60] .= 60.0            # a warm rectangle
    unew = similar(u)
    heat0 = sum(u) * h^2
    @printf("grid %d×%d, h = %.4f, Δt = %.2e, c = α Δt/h² = %.2f\n", n, n, h, Δt, c)
    for step in 0:steps
        if step % every == 0
            @printf("t = %.4f  total heat = %.6f (drift %.1e)  max T = %6.2f\n",
                    step * Δt, sum(u) * h^2, sum(u) * h^2 - heat0, maximum(u))
            render(u)
        end
        laplacian_step!(unew, u, c)
        u, unew = unew, u                     # swap buffers: no copying, no allocation
    end
    return u
end

simulate()
step_alloc = let u = rand(80, 80), v = similar(u)
    laplacian_step!(v, u, 0.2)
    @allocated laplacian_step!(v, u, 0.2)
end
println("bytes allocated per time step: ", step_alloc)
```

**The scheme.** Each new value is the old value plus `c` times the discrete Laplacian, where `c = αΔt/h²`. The explicit scheme is stable only for `c ≤ 1/4` in two dimensions; with `c = 0.2` every step is a weighted average of a cell and its neighbours, so temperatures can never overshoot (try `c = 0.3` by changing the 0.2 in `Δt` and watch the solution blow up into a checkerboard of huge values).

**Boundaries.** For an insulated edge, the heat flux through the boundary is zero, which the scheme implements by pretending there is a "ghost" cell beyond the edge with the same temperature as the edge cell. `max(i - 1, 1)` and `min(i + 1, n)` do exactly that without special cases. With these boundaries the discrete scheme conserves the sum of all values exactly (up to rounding): every unit of heat leaving one cell enters a neighbour. The "drift" column verifies it stays at the level of rounding error.

**Performance.** `laplacian_step!` loops with `j` outside and `i` inside (column-major), and `@inbounds` tells Julia to skip bounds checks inside the loop because the `max`/`min` clamps already keep indices valid (Module 15 explains when this is safe). The two buffers `u` and `unew` are allocated once; `u, unew = unew, u` swaps which one is "current". The last lines confirm that a time step allocates **zero bytes**.

**Output.** `render` samples the grid with `range(1, n; length=…)` and maps each temperature to one of ten characters from cold (space) to hot (`@`), producing a picture of the two hot spots spreading and merging until the plate approaches the uniform average temperature. `@views u[10:25, 10:25] .= 100.0` sets the initial hot square through a view, in place.
:::
