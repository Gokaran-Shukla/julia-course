---
title: Linear Algebra
part: Part IV · Scientific Computing
focus: ★★★ Essential
time: 9 h
summary: The LinearAlgebra standard library — vectors, matrices, dot and norm, transpose versus adjoint, the identity I; solving Ax = b with the backslash operator and why you never form inv(A); factorizations (LU, Cholesky, QR, eigen, SVD) as reusable objects; structured matrix types (Diagonal, Tridiagonal, Symmetric, Hermitian, triangular) and how dispatch picks the fast algorithm; conditioning and accuracy; least squares and low-rank approximation; BLAS and LAPACK underneath, in-place mul! and ldiv!. Project: the finite-difference Schrödinger equation — energy levels of the particle in a box and the harmonic oscillator, convergence with grid spacing, and a hand-written shift-and-invert eigensolver.
---

Most of scientific computing reduces to linear algebra sooner or later: a differential equation becomes a matrix, a fit becomes a least-squares problem, a quantum system becomes an eigenvalue problem. Julia's `LinearAlgebra` standard library wraps the same optimised BLAS and LAPACK libraries that NumPy, MATLAB and R use, but it adds something those don't have: **matrix types that carry structure**, so that `A \ b` automatically uses the right algorithm for a diagonal, tridiagonal, triangular, symmetric or general `A`.

## 19.1 Vectors and matrices

`using LinearAlgebra` brings in the operations; the arrays themselves are the ordinary `Vector` and `Matrix` from Module 6.

```julia
using LinearAlgebra
u = [1.0, 2.0, 2.0]
v = [3.0, 0.0, -4.0]
println("dot(u, v) = ", dot(u, v), "   u ⋅ v = ", u ⋅ v)       # type ⋅ as \cdot<Tab>
println("norm(u) = ", norm(u), "   norm(v, 1) = ", norm(v, 1), "   norm(v, Inf) = ", norm(v, Inf))
println("u × v = ", u × v)                                       # cross product, \times<Tab>
println("normalize(u) = ", normalize(u))

A = [2.0 1.0; 1.0 3.0]
println("A * u[1:2] = ", A * u[1:2])
println("tr = ", tr(A), "   det = ", det(A), "   rank = ", rank(A))
println("A + 2I = ", A + 2I)                 # I is the identity of whatever size is needed
```

`I` is a `UniformScaling`: it has no size, and adapts to the matrix it is combined with, so `A + 2I` adds 2 to the diagonal without building an identity matrix. `norm(x, p)` gives any p-norm; `opnorm(A)` gives the matrix (operator) 2-norm, while `norm(A)` treats `A` as a long vector (the Frobenius norm).

### Transpose and adjoint

`A'` is the **adjoint** (conjugate transpose); `transpose(A)` doesn't conjugate. For real matrices they agree; for complex ones they don't, and physics almost always wants the adjoint.

```julia
using LinearAlgebra
z = [1 + 2im, 3 - im]
println("z' * z = ", z' * z, "     (|z|² — real, as it must be)")
println("transpose(z) * z = ", transpose(z) * z)
B = [1 2; 3 4]
Bt = B'
println(typeof(Bt))
Bt[1, 2] = 30                       # writes through to B: the adjoint is a lazy view
println("B is now ", B)
println("copy(B') is a new Matrix: ", typeof(copy(B')))
```

`B'` doesn't copy anything: it returns an `Adjoint` wrapper that swaps the indices when read. Multiplying by `A'` therefore calls BLAS with a "transposed" flag instead of building a transposed copy. Use `copy(A')` or `Matrix(A')` when you actually need the new layout (for example to iterate down columns of the transpose).

:::mem B' is a lazy wrapper around the same memory (shown in column-major order), not a new matrix
```julia
B = [1 2; 3 4]
Bt = B'
Bt[1, 2] = 30
C = copy(Bt)
```
@ 1 | B is an ordinary matrix; B' creates a small Adjoint wrapper pointing at the same memory
stack Main
  B : Matrix{Int64} -> #a
  Bt : Adjoint -> #b *
heap
  #a : Matrix{Int64} = 1 | 3 | 2 | 4
  #b : Adjoint wrapper = ->#a *
@ 2 | Bt[1, 2] = 30 writes B[2, 1]: the wrapper swaps the indices and stores into B's memory
stack Main
  B : Matrix{Int64} -> #a
  Bt : Adjoint -> #b
heap
  #a : Matrix{Int64} = 1 | 30 | 2 | 4 *
  #b : Adjoint wrapper = ->#a
@ 3 | copy(Bt) allocates a new matrix with the transposed layout; later changes to B don't affect it
stack Main
  B : Matrix{Int64} -> #a
  Bt : Adjoint -> #b
  C : Matrix{Int64} -> #c *
heap
  #a : Matrix{Int64} = 1 | 30 | 2 | 4
  #b : Adjoint wrapper = ->#a
  #c : Matrix{Int64} = 1 | 2 | 30 | 4 *
:::

## 19.2 Solving linear systems

To solve **Ax = b**, write `x = A \ b` ("A divides b from the left"). Don't write `inv(A) * b`: computing the inverse costs about three times as much work as solving, and it is less accurate.

```julia heavy
using LinearAlgebra, Random
Random.seed!(1)
n = 300
A = randn(n, n) + n * I            # well conditioned
b = randn(n)
A \ b; inv(A) * b                  # compile first
t1 = @elapsed x1 = A \ b
t2 = @elapsed x2 = inv(A) * b
println("A \\ b:      ", round(t1 * 1e3; digits=2), " ms, residual ", norm(A * x1 - b))
println("inv(A) * b: ", round(t2 * 1e3; digits=2), " ms, residual ", norm(A * x2 - b))
```

For a general square matrix, `\` performs an **LU factorization** with partial pivoting (PA = LU) and then two triangular solves. If you need to solve with the same `A` for many right-hand sides, factor once and reuse the factorization object, which costs O(n³) once and O(n²) per solve:

```julia heavy
using LinearAlgebra, Random
Random.seed!(2)
n = 200
A = randn(n, n) + n * I
F = lu(A)                                  # an LU object: stores L, U and the permutation
println(typeof(F))
println("P*A ≈ L*U: ", A[F.p, :] ≈ F.L * F.U)
bs = [randn(n) for _ in 1:20]
lu(A); F \ bs[1]
t_fact = @elapsed for b in bs; A \ b; end        # refactors 20 times
t_reuse = @elapsed for b in bs; F \ b; end       # factors once
println("20 solves: refactoring ", round(t_fact * 1e3; digits=1), " ms, reusing F ", round(t_reuse * 1e3; digits=1), " ms")
println("det from the factorization: ", det(F) ≈ det(A))
```

The factorization types are:

| Function | Factorization | Requires | Used for |
|---|---|---|---|
| `lu(A)` | PA = LU | square, nonsingular | general systems, determinant |
| `cholesky(A)` | A = LLᵀ (= U'U) | symmetric positive definite | about twice as fast as LU for SPD systems; normal equations, Gaussian sampling |
| `qr(A)` | A = QR | any shape | least squares, orthogonal bases |
| `eigen(A)` | A = VΛV⁻¹ | square | eigenvalues and vectors |
| `svd(A)` | A = UΣVᵀ | any shape | rank, conditioning, low-rank approximation, pseudo-inverse |
| `bunchkaufman`, `ldlt`, `hessenberg`, `schur` | | | specialised uses |

Every factorization object supports `\` and gives access to its parts by field (`F.L`, `F.U`, `F.Q`, `F.values`, …). Cholesky also works as a test: `isposdef(A)` attempts it and reports whether it succeeded.

### Conditioning: how much accuracy you can expect

The **condition number** κ(A) = ‖A‖‖A⁻¹‖ measures how much relative errors in b (or rounding errors in the solve) can be amplified in x. A stable algorithm like LU with pivoting gives a relative error of roughly κ(A)·ε, where ε ≈ 2.2·10⁻¹⁶. So with κ = 10¹⁰ you can expect about 6 correct digits, however carefully you compute.

```julia
using LinearAlgebra
hilbert(n) = [1 / (i + j - 1) for i in 1:n, j in 1:n]     # a famously ill-conditioned matrix
for n in (4, 8, 12)
    H = hilbert(n)
    x_true = ones(n)
    b = H * x_true
    x = H \ b
    err = norm(x - x_true) / norm(x_true)
    println("n = ", lpad(n, 2), "   cond = ", rpad(round(cond(H); sigdigits=3), 9),
            "   relative error = ", round(err; sigdigits=3))
end
```

The error grows with the condition number, exactly as predicted: by n = 12 the Hilbert matrix has κ ≈ 10¹⁶ and the answer has hardly any correct digits. The algorithm is not to blame; the problem itself is too sensitive for 16-digit arithmetic. When `cond(A)` is large, reformulate the problem (rescale variables, use an orthogonal basis, regularise) rather than hoping for a better solver.

:::quiz single
You must solve `A x = b` for the same 2000×2000 matrix `A` and 10 000 different vectors `b`, arriving one at a time. What should you do?
- [ ] compute `Ai = inv(A)` once and then `Ai * b` for each `b`
- [x] compute `F = lu(A)` once and then `F \ b` for each `b`
- [ ] call `A \ b` for each `b`: Julia caches the factorization
- [ ] stack all `b` into a matrix and call `inv(A) * B`
> Factoring once costs about (2/3)n³ operations and each solve about 2n² — the same cost per solve as multiplying by an inverse, but the inverse costs three times as much to compute and is less accurate. `A \ b` refactors every time: Julia doesn't cache factorizations. (If all the `b` were available at once, `A \ B` with a matrix `B` would also be fine.)
:::

## 19.3 Structured matrices

A tridiagonal system can be solved in O(n) instead of O(n³), a diagonal one in O(n), a triangular one in O(n²). Julia represents structure in the **type**, so the right algorithm is chosen by dispatch (Module 9), and only the needed entries are stored.

```julia
using LinearAlgebra
n = 6
d = fill(2.0, n); e = fill(-1.0, n - 1)
T = SymTridiagonal(d, e)            # stores 2n - 1 numbers, not n²
display(T)
D = Diagonal([1.0, 2.0, 3.0])
U = UpperTriangular([1.0 2 3; 0 4 5; 0 0 6])
S = Symmetric([4.0 1 2; 0 5 3; 0 0 6])        # uses the upper triangle only; the lower is ignored
println(typeof(D * U), "   ", typeof(U * U), "   ", typeof(D \ [1.0, 2, 3]))
println("S[3, 1] = ", S[3, 1], " (read from the upper triangle)")
println("eigvals(S) are real and sorted: ", eigvals(S))
```

Operations between structured types keep the structure when they can: a diagonal times an upper-triangular matrix is upper triangular, and the result type says so. Wrapping a dense matrix in `Symmetric` or `Hermitian` is a promise (it reads only one triangle) that lets `eigen` use the symmetric algorithm, which is faster and returns real eigenvalues in ascending order and orthonormal eigenvectors.

How much does it matter? Here is the same tridiagonal system solved four ways:

```julia heavy
using LinearAlgebra
n = 1000
d = fill(2.0, n); e = fill(-1.0, n - 1)
T = SymTridiagonal(d, e)
Td = Tridiagonal(e, d, e)
M = Matrix(T)                         # dense copy: 8 MB
b = ones(n)
T \ b; Td \ b; M \ b; Symmetric(M) \ b
for (name, A) in (("SymTridiagonal", T), ("Tridiagonal", Td), ("dense Matrix", M), ("Symmetric dense", Symmetric(M)))
    t = @elapsed x = A \ b
    println(rpad(name, 16), lpad(round(t * 1e3; digits=3), 9), " ms   residual ", round(norm(T * x - b); sigdigits=2))
end
```

All four give the same answer; the structured ones are hundreds or thousands of times faster and use a tiny fraction of the memory. The lesson generalises: **tell Julia what you know about your matrix**. Most physics matrices (finite-difference Laplacians, tight-binding Hamiltonians, covariance matrices) have structure worth declaring.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] `A'` for a complex matrix gives the conjugate transpose, as a lazy wrapper
- [x] `Symmetric(A)` reads only one triangle of `A`, and `eigen` on it returns real, sorted eigenvalues
- [ ] `inv(A) * b` is the recommended way to solve a linear system because it is easier to read
- [x] `A + 3I` adds 3 to the diagonal without allocating an identity matrix
- [ ] `norm(A)` for a matrix returns its largest singular value
> `'` is the adjoint and returns an `Adjoint` view; `Symmetric` uses the upper triangle by default (`:L` selects the lower one); `inv` is slower and less accurate than `\`; `I` is a `UniformScaling` with no stored size; `norm(A)` is the Frobenius norm — the largest singular value is `opnorm(A)`.
:::

## 19.4 Eigenvalues and the singular value decomposition

`eigen(A)` returns an object with `.values` and `.vectors`; `eigvals` and `eigvecs` return one part. For a Hermitian matrix you can ask for only some of the eigenvalues, by index range or by value interval, which is much cheaper than computing all of them.

```julia
using LinearAlgebra
H = Hermitian([2.0 1im 0; -1im 2 1im; 0 -1im 2])
E = eigen(H)
println("eigenvalues: ", round.(E.values; digits=6))
V = E.vectors
println("orthonormal: ", V' * V ≈ I, "    H V = V Λ: ", H * V ≈ V * Diagonal(E.values))
n = 1000
T = SymTridiagonal(fill(2.0, n), fill(-1.0, n - 1))
eigvals(T, 1:3)
t_all = @elapsed eigvals(T)
t_few = @elapsed λ = eigvals(T, 1:3)             # only the three lowest
println("three lowest: ", λ, "  (all: ", round(t_all * 1e3; digits=1), " ms, three: ", round(t_few * 1e3; digits=2), " ms)")
println("exact:        ", [2 - 2cos(k * π / (n + 1)) for k in 1:3])
```

The tridiagonal matrix with 2 on the diagonal and −1 beside it is the discrete second derivative (times −h²), and its eigenvalues are known exactly, which makes it a good test case. You'll use it in the project.

The **singular value decomposition** A = UΣVᵀ exists for every matrix of any shape. The singular values σ₁ ≥ σ₂ ≥ … ≥ 0 tell you the rank (how many are nonzero), the condition number (σ₁/σₙ), and the best low-rank approximation: keeping the k largest singular values gives the closest rank-k matrix in both the 2-norm and the Frobenius norm (the Eckart–Young theorem).

```julia heavy
using LinearAlgebra, Random
Random.seed!(3)
m, n = 100, 60
# a matrix that is "really" rank 5, plus a little noise
A = randn(m, 5) * randn(5, n) + 1e-3 * randn(m, n)
F = svd(A)
println("first 8 singular values: ", round.(F.S[1:8]; sigdigits=3))
for k in (1, 3, 5, 10)
    Ak = F.U[:, 1:k] * Diagonal(F.S[1:k]) * F.Vt[1:k, :]
    println("rank ", lpad(k, 2), " approximation: relative error ", round(norm(A - Ak) / norm(A); sigdigits=3),
            ", storage ", k * (m + n + 1), " numbers instead of ", m * n)
end
println("numerical rank (singular values above 1 % of the largest): ", count(>(1e-2 * F.S[1]), F.S))
```

The singular values drop by nearly four orders of magnitude after the fifth, revealing the true rank, and the rank-5 approximation captures the matrix up to the noise level with about an eighth of the storage. This is the mathematics behind image compression, principal component analysis and model reduction.

### Least squares

An overdetermined system (more equations than unknowns) has no exact solution; `A \ b` with a tall `A` returns the **least-squares** solution, minimising ‖Ax − b‖, using a QR factorization. That is how to fit a model that is linear in its parameters:

```julia heavy
using LinearAlgebra, Random
Random.seed!(4)
t = range(0, 2; length=40)
y = @. 1.5 - 0.8t + 0.3t^2 + 0.02 * randn()          # noisy quadratic data
A = [ones(length(t)) t t .^ 2]                         # design matrix: one column per basis function
c = A \ y
println("fitted coefficients: ", round.(c; digits=4), "   (true: 1.5, -0.8, 0.3)")
r = y - A * c
println("residual norm: ", round(norm(r); digits=4), "   residual ⟂ columns: ", round(norm(A' * r); sigdigits=2))
# the normal equations give the same answer here, but square the condition number:
c2 = (A' * A) \ (A' * y)
κ(M) = (s = svdvals(M); s[1] / s[end])                # the 2-norm condition number, as cond(M) computes it
println("normal equations agree: ", c ≈ c2, "   cond(A) = ", round(κ(A); sigdigits=3), ", cond(A'A) = ", round(κ(A' * A); sigdigits=3))
```

The residual is orthogonal to every column of A, which is the defining property of the least-squares solution. Solving the normal equations AᵀAc = Aᵀy is tempting but squares the condition number, so it loses twice as many digits; prefer `A \ y` (QR) or, for rank-deficient problems, `pinv(A) * y` or the SVD.

## 19.5 BLAS, LAPACK and doing it in place

Underneath, dense matrix multiplication calls **BLAS** (`gemm`, `gemv`, …) and the factorizations call **LAPACK**. Julia ships OpenBLAS. A good BLAS multiplies matrices at a large fraction of the processor's peak speed by blocking for the cache (Module 16) and using SIMD instructions; a naive triple loop is far slower.

```julia
using LinearAlgebra
function matmul_naive(A, B)
    m, k = size(A); n = size(B, 2)
    C = zeros(m, n)
    for j in 1:n, p in 1:k, i in 1:m           # column-major friendly loop order
        C[i, j] += A[i, p] * B[p, j]
    end
    return C
end
n = 300
A = rand(n, n); B = rand(n, n)
matmul_naive(A, B); A * B
t1 = @elapsed C1 = matmul_naive(A, B)
t2 = @elapsed C2 = A * B
flops = 2n^3
println("naive loops: ", round(flops / t1 / 1e9; digits=2), " GFLOP/s")
println("BLAS:        ", round(flops / t2 / 1e9; digits=2), " GFLOP/s   (", BLAS.get_num_threads(), " BLAS thread(s))")
println("same result: ", C1 ≈ C2)
```

To avoid allocating a new result every time, use the in-place forms: `mul!(C, A, B)` computes C = AB into an existing `C`, the five-argument `mul!(C, A, B, α, β)` computes C = αAB + βC, and `ldiv!(F, b)` overwrites `b` with the solution `F \ b`. Factorizations have in-place versions too (`lu!`, `cholesky!`, `qr!`) that overwrite the input matrix.

```julia
using LinearAlgebra
n = 200
A = rand(n, n); x = rand(n); y = zeros(n)
mul!(y, A, x)
println("mul! allocations: ", @allocated mul!(y, A, x))
mul!(y, A, x, 2.0, 0.5)                       # y = 2Ax + 0.5y, still no allocation
F = cholesky(Symmetric(A' * A + n * I))
b = rand(n); sol = copy(b)
ldiv!(F, sol)                                 # sol is overwritten with F \ b
println("ldiv! correct: ", sol ≈ F \ b)
```

BLAS runs its own thread pool, separate from Julia's threads (`BLAS.set_num_threads(k)`). When you parallelise many small independent solves with Julia threads (Module 18), set BLAS to one thread to avoid oversubscribing the cores.

## Exercises

:::exercise QR by modified Gram–Schmidt
Write `mgs(A)` that returns `(Q, R)` with `Q` (m×n) having orthonormal columns and `R` (n×n) upper triangular such that `Q * R ≈ A`, for a tall matrix `A` (m ≥ n) with full column rank. Use **modified** Gram–Schmidt: for each column k, normalise it to get q_k, then immediately remove its q_k component from all the later columns. Return `R` as an `UpperTriangular` matrix. The tests check the factorization, orthogonality on an ill-conditioned matrix, and the type of `R`.

```julia starter
using LinearAlgebra
function mgs(A)
    m, n = size(A)
    Q = float(copy(A))
    R = zeros(n, n)
    for k in 1:n
        R[k, k] = norm(Q[:, k])
        Q[:, k] ./= R[k, k]
    end
    return Q, R
end
```

```julia solution
using LinearAlgebra
function mgs(A)
    m, n = size(A)
    Q = float(copy(A))                         # work on a floating-point copy
    R = zeros(eltype(Q), n, n)
    for k in 1:n
        qk = view(Q, :, k)
        R[k, k] = norm(qk)
        qk ./= R[k, k]                         # normalise column k
        for j in k+1:n                         # remove the q_k component from later columns
            qj = view(Q, :, j)
            R[k, j] = dot(qk, qj)
            qj .-= R[k, j] .* qk
        end
    end
    return Q, UpperTriangular(R)
end
```

```julia tests
using LinearAlgebra
A = [sin(i * j) + (i == j) for i in 1:8, j in 1:5]       # a fixed 8×5 test matrix
Q, R = mgs(A)
@check size(Q) == (8, 5) && size(R) == (5, 5)
@check R isa UpperTriangular
@check_close Q * R A tol=1e-12
orth_err(Q) = maximum(abs(dot(Q[:, i], Q[:, j]) - (i == j)) for i in 1:size(Q, 2), j in 1:size(Q, 2))
@check orth_err(Q) < 1e-12
@check all(R[k, k] > 0 for k in 1:5)
# an ill-conditioned matrix: classical Gram–Schmidt loses orthogonality here, modified much less so
V = [1 / (i + j - 1) for i in 1:12, j in 1:6]
@check orth_err(mgs(V)[1]) < 1e-6
@check_close mgs([3 0; 4 5])[1] [0.6 -0.8; 0.8 0.6] tol=1e-12
check_done()
```

**Line by line.** `float(copy(A))` makes a floating-point working copy (an integer input would otherwise fail at the division). For each column k, its norm becomes the diagonal entry R[k, k] and the column is normalised in place through a `view`, so no temporary columns are allocated. The inner loop is what makes it *modified* Gram–Schmidt: as soon as q_k is known, its component is subtracted from every later column, so each later projection is taken against an already partly orthogonalised vector. Classical Gram–Schmidt computes all projections of the original column at once and loses orthogonality roughly in proportion to κ(A)², while the modified version loses it in proportion to κ(A). The starter normalises the columns but never orthogonalises them and never fills the upper part of R. In practice use `qr(A)`, which uses Householder reflections and keeps Q orthogonal to machine precision regardless of conditioning.
:::

:::exercise The Thomas algorithm for tridiagonal systems
Write `thomas(a, b, c, d)` that solves a tridiagonal system in O(n): `b` (length n) is the diagonal, `a` (length n−1) the sub-diagonal, `c` (length n−1) the super-diagonal and `d` the right-hand side. Use forward elimination followed by back substitution, without pivoting (assume the matrix is diagonally dominant). Don't modify the inputs. Return the solution vector.

```julia starter
function thomas(a, b, c, d)
    n = length(b)
    x = zeros(n)
    for i in 1:n
        x[i] = d[i] / b[i]
    end
    return x
end
```

```julia solution
function thomas(a, b, c, d)
    n = length(b)
    T = float(promote_type(eltype(a), eltype(b), eltype(c), eltype(d)))
    cp = Vector{T}(undef, n - 1)               # modified super-diagonal
    dp = Vector{T}(undef, n)                   # modified right-hand side
    cp1 = n > 1 ? c[1] / b[1] : zero(T)
    n > 1 && (cp[1] = cp1)
    dp[1] = d[1] / b[1]
    for i in 2:n                               # forward elimination
        m = b[i] - a[i-1] * cp[i-1]
        i < n && (cp[i] = c[i] / m)
        dp[i] = (d[i] - a[i-1] * dp[i-1]) / m
    end
    x = similar(dp)
    x[n] = dp[n]
    for i in n-1:-1:1                          # back substitution
        x[i] = dp[i] - cp[i] * x[i+1]
    end
    return x
end
```

```julia tests
using LinearAlgebra, Random
Random.seed!(11)
n = 50
a = randn(n - 1); c = randn(n - 1); b = 4 .+ abs.(randn(n)); d = randn(n)
x = thomas(a, b, c, d)
@check_close x Tridiagonal(a, b, c) \ d tol=1e-10
a0 = copy(a); thomas(a, b, c, d)
@check a == a0
@check_close thomas([-1.0, -1.0], [2.0, 2.0, 2.0], [-1.0, -1.0], [1.0, 0.0, 1.0]) [1.0, 1.0, 1.0] tol=1e-12
@check_close thomas(Float64[], [4.0], Float64[], [2.0]) [0.5] tol=1e-15
N = 100_000
xs = thomas(fill(-1.0, N - 1), fill(2.5, N), fill(-1.0, N - 1), ones(N))
@check_close xs SymTridiagonal(fill(2.5, N), fill(-1.0, N - 1)) \ ones(N) tol=1e-9
check_done()
```

**Line by line.** Forward elimination subtracts a multiple of row i−1 from row i to remove the sub-diagonal entry; after that step row i has diagonal `m`, which we divide through, leaving a 1 on the diagonal, `cp[i]` above it and `dp[i]` on the right. Back substitution then reads off x[n] and works upwards. Each row is touched twice, so the cost is O(n) time and memory, compared with O(n³) for a dense solve. Without pivoting the algorithm is stable when the matrix is diagonally dominant, which finite-difference matrices usually are; `Tridiagonal(a, b, c) \ d` in LinearAlgebra does the same elimination with partial pivoting, which is safe for any nonsingular matrix. The starter divides by the diagonal only, which is correct just for a diagonal matrix.
:::

## Challenge questions

**1.** `A \ b` with a 1000×1000 `Matrix` takes 25 ms. Roughly how long does it take for 2000×2000, and for a 2000×2000 `SymTridiagonal`?

:::answer Answer
A dense solve costs O(n³) (the LU factorization dominates), so doubling n multiplies the time by about 8: around 200 ms. A symmetric tridiagonal solve costs O(n), so doubling n only doubles a time that was microseconds to begin with: around 10–20 µs. At these sizes the structured solve is roughly ten thousand times faster.
:::

**2.** Why does `eigen(Hermitian(H))` return real eigenvalues even when rounding errors make `H` slightly non-Hermitian, while `eigen(H)` on the plain matrix may return eigenvalues with tiny imaginary parts?

:::answer Answer
`Hermitian(H)` reads only one triangle and treats the matrix as exactly Hermitian, so LAPACK's Hermitian solver (`zheevr`) is used, which works with a real tridiagonal reduction and can only produce real eigenvalues and orthonormal eigenvectors. On a plain `Matrix`, Julia first checks `ishermitian(H)` exactly; if rounding has made the two triangles differ in the last bit, it uses the general non-symmetric solver, which returns complex eigenvalues with tiny spurious imaginary parts, unsorted, and eigenvectors that are not exactly orthogonal. Wrap physics Hamiltonians in `Hermitian` explicitly.
:::

**3.** You solve a least-squares fit with the normal equations and get coefficients that change in the fourth digit when you add tiny noise to the data. `cond(A)` is 10⁶. What is going on, and what would you do?

:::answer Answer
The normal equations use AᵀA, whose condition number is cond(A)² = 10¹², so you can expect only about 4 correct digits (10⁻¹⁶ × 10¹²), which is what you observe. Solve with `A \ y` (QR), which works with cond(A) = 10⁶ and gives about 10 digits. Better still, reduce cond(A) itself: rescale columns to similar norms, centre the variable (use t − t̄ instead of t), or use an orthogonal polynomial basis (Chebyshev, Legendre) instead of monomials 1, t, t², ….
:::

## Module project: the finite-difference Schrödinger equation

**Goal.** Compute energy levels of a quantum particle in one dimension by turning the Schrödinger equation into a matrix eigenvalue problem. In units with ħ = m = 1,

−½ ψ″(x) + V(x) ψ(x) = E ψ(x).

On a grid x_i = x₀ + i·h, the second derivative becomes (ψ_{i−1} − 2ψ_i + ψ_{i+1})/h², so the Hamiltonian is a symmetric tridiagonal matrix with diagonal 1/h² + V(x_i) and off-diagonal −1/(2h²). Then:

1. build the Hamiltonian as a `SymTridiagonal` for any potential;
2. compute the lowest levels of the **particle in a box** (exact E_n = n²π²/(2L²)) and the **harmonic oscillator** V = x²/2 (exact E_n = n + ½);
3. measure how the error falls as the grid is refined, and confirm the O(h²) convergence of the three-point formula;
4. write your own **shift-and-invert inverse iteration** using the O(n) tridiagonal solve, and use it to find the level closest to a target energy and its wavefunction;
5. compare the dense and structured eigen-solvers for speed.

:::answer Full solution with line-by-line explanation
```julia
using LinearAlgebra
fix(x, d) = round(x; digits=d)          # fixed decimals, for printing
sig(x, d) = round(x; sigdigits=d)       # significant digits

"Finite-difference Hamiltonian on N interior points of (a, b), ψ = 0 at both ends."
function hamiltonian(V, a, b, N)
    h = (b - a) / (N + 1)
    x = [a + i * h for i in 1:N]
    d = @. 1 / h^2 + V(x)
    e = fill(-1 / (2h^2), N - 1)
    return SymTridiagonal(d, e), x, h
end

# ---- 1. particle in a box of length L = 1 ----
L = 1.0
H, x, h = hamiltonian(x -> 0.0, 0.0, L, 400)
E = eigvals(H, 1:5)
println("particle in a box, N = 400 (h = ", round(h; sigdigits=3), ")")
for n in 1:5
    exact = n^2 * π^2 / (2L^2)
    println("  n = ", n, "   E = ", rpad(fix(E[n], 6), 11), " exact ", rpad(fix(exact, 6), 11), " rel. error ", sig(abs(E[n] - exact) / exact, 3))
end

# ---- 2. harmonic oscillator on (-10, 10) ----
H, x, h = hamiltonian(x -> x^2 / 2, -10.0, 10.0, 2000)
E = eigvals(H, 1:6)
println("\nharmonic oscillator, N = 2000")
for n in 0:5
    println("  n = ", n, "   E = ", rpad(fix(E[n+1], 6), 9), "  exact ", n + 0.5)
end

# ---- 3. convergence: error of the ground state vs h ----
println("\nconvergence of the oscillator ground state")
prev = NaN
for N in (100, 200, 400, 800, 1600)
    Hn, _, hn = hamiltonian(x -> x^2 / 2, -10.0, 10.0, N)
    err = abs(eigvals(Hn, 1:1)[1] - 0.5)
    println("  N = ", lpad(N, 4), "   h = ", rpad(fix(hn, 4), 7), "  error ", rpad(sig(err, 4), 11),
            isnan(prev) ? "" : "ratio $(fix(prev / err, 2))")
    global prev = err
end

# ---- 4. shift-and-invert inverse iteration ----
"Eigenpair of the symmetric tridiagonal H closest to the shift σ."
function shift_invert(H::SymTridiagonal, σ; tol=1e-12, maxiter=100)
    F = ldlt(H - σ * I)                    # O(n) factorization of the shifted matrix, done once
    v = normalize(ones(size(H, 1)))
    λ = σ
    for it in 1:maxiter
        w = F \ v                          # O(n) solve: amplifies the eigenvector nearest σ
        v = normalize(w)
        λnew = dot(v, H * v)               # Rayleigh quotient
        if abs(λnew - λ) < tol * max(1, abs(λnew))
            return λnew, v, it
        end
        λ = λnew
    end
    return λ, v, maxiter
end

λ, ψ, its = shift_invert(H, 3.3)
println("\nshift-and-invert near σ = 3.3: E = ", fix(λ, 8), " after ", its, " iterations (expected 3.5)")
nodes = count(i -> sign(ψ[i]) != sign(ψ[i+1]) && abs(ψ[i]) + abs(ψ[i+1]) > 1e-8, 1:length(ψ)-1)
println("nodes in the wavefunction: ", nodes, "  (the n = 3 state has 3)")
ψn = ψ / sqrt(h)                            # normalise so that Σ |ψ|² h = 1
println("⟨x²⟩ = ", fix(sum(@. x^2 * ψn^2) * h, 6), "   (exact for n = 3: n + ½ = 3.5)")

# ---- 5. dense vs structured eigensolvers ----
Hs, _, _ = hamiltonian(x -> x^2 / 2, -10.0, 10.0, 800)
Hd = Symmetric(Matrix(Hs))                  # the same matrix stored densely
eigvals(Hs, 1:6); eigvals(Hd)
t1 = @elapsed eigvals(Hs, 1:6)
t2 = @elapsed eigvals(Hd)
println("\nN = 800: SymTridiagonal, 6 levels ", fix(t1 * 1e3, 2), " ms;  dense Symmetric, all levels ", fix(t2 * 1e3, 1), " ms")
```

**Results.** For the box the lowest levels agree with n²π²/2 to a relative error of 5·10⁻⁶ for n = 1, growing as n² (10⁻⁴ by n = 5) because higher states oscillate faster and are resolved by fewer grid points per wavelength. The oscillator levels come out as 0.5, 1.5, 2.5, … to four or five decimal places. Each doubling of N divides the error by four (ratio ≈ 4.00), the signature of a second-order method: the three-point formula's truncation error is (h²/12)ψ⁗. Shift-and-invert locks onto the level nearest 3.3, which is E = 3.5, in about thirty iterations, and its wavefunction has three nodes and ⟨x²⟩ = 3.5, both as theory predicts for n = 3. The structured solver asked for six levels is about thirty times faster than the dense symmetric solver computing all of them.

**Line by line.**

- `hamiltonian` builds only the diagonal and off-diagonal, O(N) memory; the boundary condition ψ = 0 at the walls is built in by leaving out the end points. The potential is passed as a function, so the same code handles any V (Module 13).
- `eigvals(H, 1:5)` asks LAPACK for only the lowest five eigenvalues of the tridiagonal matrix (bisection plus inverse iteration), which costs much less than computing all N.
- In the convergence loop, `global prev` is needed because the loop is at top level (Module 3).
- `shift_invert` factors H − σI once with `ldlt`, the LDLᵀ factorization for symmetric tridiagonal matrices, which handles the indefinite shifted matrix. Each iteration multiplies by (H − σI)⁻¹, whose largest eigenvalue is 1/(E_k − σ) for the level E_k nearest σ, so that component grows fastest; the Rayleigh quotient vᵀHv estimates the eigenvalue with an error proportional to the square of the eigenvector error. The convergence rate is |E_k − σ|/|E_j − σ| for the next-nearest level E_j, here 0.2/0.8 = 0.25 per iteration, so reaching a 10⁻¹² tolerance takes a few dozen iterations. A shift closer to the target converges faster.
- The node count is a physical check: the n-th excited state has n nodes. Values that are both nearly zero (the far tails) are skipped so that rounding noise isn't counted.
- The eigenvector is normalised as a vector (Σψ² = 1); dividing by √h turns it into a sampled wavefunction with ∫|ψ|² dx = 1, so sums times h approximate integrals.
- The final comparison shows the value of telling Julia what you know: a dense `Symmetric` matrix uses the dense symmetric solver for all levels, while the `SymTridiagonal` type uses the tridiagonal solver for only the levels you ask for. (A plain `Matrix` would first be checked for exact symmetry, then handled like the `Symmetric` one, or by the slower general solver if a rounding error broke the symmetry.)
:::
