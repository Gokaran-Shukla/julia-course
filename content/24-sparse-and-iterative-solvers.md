---
title: Sparse Matrices and Iterative Solvers
part: Part IV · Scientific Computing
focus: ★★ Important
time: 8 h
summary: Matrices that are mostly zeros — the SparseArrays standard library and the compressed sparse column (CSC) format; building sparse matrices from triplets and with kron (2D and 3D Laplacians); sparse direct solvers (UMFPACK, CHOLMOD), fill-in and orderings; iterative methods — Jacobi, the conjugate gradient method from scratch, convergence and the condition number, preconditioning; matrix-free operators; the Lanczos method for extreme eigenvalues of huge matrices; the package landscape (Krylov.jl, IterativeSolvers.jl, KrylovKit.jl, Arpack.jl). Project: electrostatics in a box — the 2D Poisson equation with direct, CG and preconditioned CG solvers, scaling with grid size, and the vibration modes of a drum by Lanczos.
---

A finite-difference Laplacian on a 1000×1000 grid is a matrix with 10¹² entries, of which only 5·10⁶ are nonzero. Stored densely it would need 8 TB; stored **sparsely**, 80 MB. Nearly every large matrix in science — discretised PDEs, networks, tight-binding Hamiltonians, finite elements — is sparse, and exploiting that turns impossible problems into routine ones.

## 24.1 The CSC format

Julia's `SparseMatrixCSC` stores a matrix in **compressed sparse column** form, three arrays:

- `nzval`: the nonzero values, column by column;
- `rowval`: the row index of each stored value;
- `colptr`: where each column starts in the other two arrays (length n + 1; column j occupies positions `colptr[j]:colptr[j+1]-1`).

```julia
using SparseArrays
A = sparse([1, 3, 2, 1, 3], [1, 1, 2, 3, 3], [4.0, 1.0, 5.0, 2.0, 6.0], 3, 3)   # (rows, cols, values) triplets
println(Matrix(A))
println("colptr = ", A.colptr, "   rowval = ", A.rowval, "   nzval = ", A.nzval)
println("nnz = ", nnz(A), " of ", length(A), " entries")
I, J, V = findnz(A)                                # back to triplets
println("triplets: ", collect(zip(I, J, V)))
println("A * [1, 1, 1] = ", A * [1.0, 1.0, 1.0])
```

Column access is fast (a contiguous slice), and so is `A * x`, which runs over each column's stored entries. Row access and inserting new nonzeros into an existing matrix are slow (everything after the insertion point must shift), so **build sparse matrices from triplets in one go** with `sparse(I, J, V, m, n)`, which also sums duplicate entries — convenient for assembling finite elements.

:::mem The CSC layout of the 3×3 example
```julia
A = sparse([1, 3, 2, 1, 3], [1, 1, 2, 3, 3], [4.0, 1.0, 5.0, 2.0, 6.0], 3, 3)
```
@ 1 | the matrix [4 0 2; 0 5 0; 1 0 6] stored as three arrays; colptr[j] is where column j starts
stack Main
  A : SparseMatrixCSC{Float64, Int64} -> #a *
heap
  #a : SparseMatrixCSC = m: 3 | n: 3 | colptr: ->#c | rowval: ->#r | nzval: ->#v *
  #c : Vector{Int64} = 1 | 3 | 4 | 6 *
  #r : Vector{Int64} = 1 | 3 | 2 | 1 | 3 *
  #v : Vector{Float64} = 4.0 | 1.0 | 5.0 | 2.0 | 6.0 *
:::

## 24.2 Building structured sparse matrices

The 1D second-difference matrix is tridiagonal; `spdiagm` builds it from its diagonals. The 2D Laplacian on an n×n grid follows from **Kronecker products**: L₂ = I ⊗ L₁ + L₁ ⊗ I, because the second derivative in x acts within each grid row and the one in y across rows.

```julia
using SparseArrays, LinearAlgebra
lap1d(n) = spdiagm(-1 => ones(n - 1), 0 => fill(-2.0, n), 1 => ones(n - 1))
function lap2d(n)
    L1 = lap1d(n); Id = sparse(1.0I, n, n)
    return kron(Id, L1) + kron(L1, Id)
end
L = lap2d(4)
println(size(L), " with ", nnz(L), " nonzeros; dense would store ", length(L))
println("row 6 (an interior point): ", Vector(L[6, :]))
for n in (100, 300)
    Ln = lap2d(n)
    println("n = ", n, ": ", size(Ln, 1), " unknowns, ", nnz(Ln), " nonzeros, ",
            round(Base.summarysize(Ln) / 2^20; digits=1), " MiB (dense: ", round(8 * size(Ln, 1)^2 / 2^30; digits=1), " GiB)")
end
```

Each row has at most five nonzeros (the point and its four neighbours), so the storage grows linearly with the number of unknowns, while a dense matrix grows quadratically.

## 24.3 Sparse direct solvers

`A \ b` with a sparse `A` calls a sparse direct solver from SuiteSparse: **CHOLMOD** (sparse Cholesky) for symmetric positive definite matrices, **UMFPACK** (sparse LU) otherwise. The difficulty is **fill-in**: the factors of a sparse matrix are usually much denser than the matrix. Good solvers reorder rows and columns first (approximate minimum degree, nested dissection) to reduce fill-in.

```julia
using SparseArrays, LinearAlgebra
lap2d(n) = (L1 = spdiagm(-1 => ones(n - 1), 0 => fill(-2.0, n), 1 => ones(n - 1));
            kron(sparse(1.0I, n, n), L1) + kron(L1, sparse(1.0I, n, n)))
n = 100
A = -lap2d(n)                          # positive definite (the negative Laplacian)
b = ones(n^2)
F = cholesky(A)                         # CHOLMOD, with a fill-reducing ordering
println("nnz(A) = ", nnz(A), "   nnz(L factor) = ", nnz(sparse(F.L)), "   fill-in ×", round(nnz(sparse(F.L)) / (nnz(A) / 2); digits=1))
x = F \ b
println("residual: ", norm(A * x - b) / norm(b))
t = @elapsed cholesky(A) \ b             # factor + solve, now that both are compiled
println("factor and solve, 10 000 unknowns: ", round(t * 1e3; digits=1), " ms")
```

For 2D problems sparse direct solvers are excellent up to millions of unknowns. In 3D the fill-in grows much faster (the separators of a 3D grid are planes, not lines), and memory runs out; that is where iterative methods take over.

## 24.4 Iterative methods: conjugate gradients

An iterative method never factors A; it only needs **products A·v**, and improves an approximation step by step. The simplest, **Jacobi iteration**, updates every unknown from its neighbours, x ← x + D⁻¹(b − Ax), but it converges painfully slowly for Laplacians (the number of iterations grows like n²).

For symmetric positive definite A, the **conjugate gradient** (CG) method is the method of choice. Each iteration minimises the error in the A-norm over a growing **Krylov subspace** span{r₀, Ar₀, A²r₀, …}, using search directions that are mutually A-conjugate, with only one matrix–vector product and a few vector operations per step:

```julia
using SparseArrays, LinearAlgebra
function cg(A, b; tol=1e-8, maxiter=10 * length(b))
    x = zero(b)
    r = copy(b)                    # residual b - A x for x = 0
    p = copy(r)
    rr = dot(r, r)
    bnorm = norm(b)
    Ap = similar(b)
    for k in 1:maxiter
        mul!(Ap, A, p)             # the only use of A
        α = rr / dot(p, Ap)
        x .+= α .* p
        r .-= α .* Ap
        rr_new = dot(r, r)
        sqrt(rr_new) < tol * bnorm && return x, k
        p .= r .+ (rr_new / rr) .* p
        rr = rr_new
    end
    return x, maxiter
end
lap2d(n) = (L1 = spdiagm(-1 => ones(n - 1), 0 => fill(-2.0, n), 1 => ones(n - 1));
            kron(sparse(1.0I, n, n), L1) + kron(L1, sparse(1.0I, n, n)))
for n in (25, 50, 100, 200)
    A = -lap2d(n); b = ones(n^2)
    x, k = cg(A, b)
    println("n = ", lpad(n, 3), " (", lpad(n^2, 5), " unknowns): ", lpad(k, 4), " CG iterations, residual ", round(norm(A * x - b) / norm(b); sigdigits=2))
end
```

The number of iterations doubles when n doubles. CG's convergence depends on the **condition number** κ: the error shrinks roughly like ((√κ − 1)/(√κ + 1))ᵏ, so about √κ iterations are needed, and for the Laplacian κ ∝ n². Still, each iteration costs only O(n²) work and memory, so CG scales to problems no direct solver can store. For non-symmetric systems, **GMRES** and **BiCGStab** play the same role.

## 24.5 Preconditioning

A **preconditioner** M ≈ A that is cheap to invert transforms the problem into one with a smaller condition number: solve M⁻¹Ax = M⁻¹b. In preconditioned CG (PCG) the only change is one application of M⁻¹ to the residual per iteration. Simple choices:

- **Jacobi (diagonal)**: M = diag(A). Free, helps when the diagonal varies a lot (for the uniform Laplacian it changes nothing).
- **Incomplete Cholesky / ILU**: a sparse factorization that drops most fill-in. Often a large improvement.
- **Multigrid**: solves the smooth error components on coarser grids; for Laplacians it gives iteration counts independent of n, the gold standard (AlgebraicMultigrid.jl).

```julia
using SparseArrays, LinearAlgebra
function pcg(A, b, Minv!; tol=1e-8, maxiter=10 * length(b))
    x = zero(b); r = copy(b)
    z = similar(b); Minv!(z, r)            # z = M⁻¹ r
    p = copy(z); rz = dot(r, z); bnorm = norm(b); Ap = similar(b)
    for k in 1:maxiter
        mul!(Ap, A, p)
        α = rz / dot(p, Ap)
        x .+= α .* p; r .-= α .* Ap
        norm(r) < tol * bnorm && return x, k
        Minv!(z, r)
        rz_new = dot(r, z)
        p .= z .+ (rz_new / rz) .* p
        rz = rz_new
    end
    return x, maxiter
end
# A diffusion problem with a strongly varying coefficient: the diagonal spans six orders of magnitude
n = 60
c = [10.0^(6 * (i - 1) / (n^2 - 1)) for i in 1:n^2]        # coefficient per grid point
L1 = spdiagm(-1 => ones(n - 1), 0 => fill(-2.0, n), 1 => ones(n - 1))
Lap = kron(sparse(1.0I, n, n), L1) + kron(L1, sparse(1.0I, n, n))
A = Diagonal(sqrt.(c)) * (-Lap) * Diagonal(sqrt.(c)) + spdiagm(0 => c)   # symmetric positive definite
b = ones(n^2)
d = Vector(diag(A))
_, k_none = pcg(A, b, (z, r) -> copyto!(z, r))
_, k_jac = pcg(A, b, (z, r) -> (z .= r ./ d))
println("CG without preconditioner: ", k_none, " iterations;  with Jacobi: ", k_jac, " iterations")
```

When the scale of the unknowns varies wildly, simply dividing by the diagonal removes most of the ill-conditioning, and the iteration count collapses. Choosing a good preconditioner is the heart of large-scale iterative solving.

:::quiz single
You must solve a 3D Poisson problem with 10⁸ unknowns on a workstation. Which approach is realistic?
- [ ] convert to a dense matrix and use `\`
- [ ] a sparse Cholesky factorization, since the matrix is symmetric positive definite
- [x] conjugate gradients with a multigrid (or at least a good incomplete-factorization) preconditioner, matrix-free if possible
- [ ] Jacobi iteration, because each iteration is cheap
> Dense storage would need 8·10¹⁶ bytes. Sparse Cholesky of a 3D grid suffers enormous fill-in (the factor has O(N^(4/3)) entries and the work grows like N²), so 10⁸ unknowns are out of reach for a workstation. Jacobi needs O(n²) ≈ 10⁵ or more iterations. Preconditioned CG needs only matrix–vector products and a few vectors of storage, and with multigrid the iteration count stays nearly constant as the grid is refined.
:::

## 24.6 Matrix-free operators

Iterative methods only ever ask for A·v, so A need not be stored at all: any object that supports `mul!(y, A, x)` (and `size`, `eltype`) will do. A stencil applied directly to the grid is faster than a stored sparse matrix, because it reads no index arrays:

```julia
using LinearAlgebra, SparseArrays
struct NegLaplacian2D
    n::Int
end
Base.size(A::NegLaplacian2D) = (A.n^2, A.n^2)
Base.eltype(::NegLaplacian2D) = Float64
function LinearAlgebra.mul!(y::AbstractVector, A::NegLaplacian2D, x::AbstractVector)
    n = A.n
    X = reshape(x, n, n); Y = reshape(y, n, n)         # views of the vectors as grids: no copies
    @inbounds for j in 1:n, i in 1:n
        s = 4X[i, j]
        i > 1 && (s -= X[i-1, j]); i < n && (s -= X[i+1, j])
        j > 1 && (s -= X[i, j-1]); j < n && (s -= X[i, j+1])
        Y[i, j] = s
    end
    return y
end
n = 300
Afree = NegLaplacian2D(n)
L1 = spdiagm(-1 => ones(n - 1), 0 => fill(-2.0, n), 1 => ones(n - 1))
Asp = -(kron(sparse(1.0I, n, n), L1) + kron(L1, sparse(1.0I, n, n)))
x = rand(n^2); y1 = similar(x); y2 = similar(x)
mul!(y1, Afree, x); mul!(y2, Asp, x)
println("same result: ", y1 ≈ y2)
t1 = @elapsed for _ in 1:20; mul!(y1, Afree, x); end
t2 = @elapsed for _ in 1:20; mul!(y2, Asp, x); end
println("matrix-free: ", round(t1 / 20 * 1e3; digits=3), " ms per product,  sparse matrix: ", round(t2 / 20 * 1e3; digits=3), " ms,  memory ",
        Base.summarysize(Afree), " bytes vs ", round(Base.summarysize(Asp) / 2^20; digits=1), " MiB")
```

The `cg` function from 24.4 works with `Afree` unchanged, because it only calls `mul!`: generic programming (Module 10) at work. Matrix-free operators are how the largest simulations (spectral methods, GPU codes, Hamiltonians of quantum lattice models in Module 28) are written.

## 24.7 Eigenvalues of huge matrices: Lanczos

For a large symmetric matrix we usually want only a few extreme eigenvalues: the ground state energy, the lowest vibration modes. The **Lanczos** algorithm builds an orthonormal basis of the Krylov subspace with a three-term recurrence, in which A becomes a small **tridiagonal** matrix T_k; the extreme eigenvalues of T_k converge rapidly to those of A, typically in a few dozen to a few hundred steps, using only products A·v.

```julia
using LinearAlgebra, SparseArrays, Random
function lanczos(A, k; rng=Xoshiro(1))
    n = size(A, 1)
    V = zeros(n, k + 1)                         # keep the basis for full reorthogonalisation
    α = zeros(k); β = zeros(k)
    v = randn(rng, n); V[:, 1] = v / norm(v)
    w = similar(v)
    for j in 1:k
        mul!(w, A, view(V, :, j))
        α[j] = dot(w, view(V, :, j))
        w .-= α[j] .* view(V, :, j)
        j > 1 && (w .-= β[j-1] .* view(V, :, j - 1))
        for i in 1:j                            # reorthogonalise against all previous vectors
            w .-= dot(view(V, :, i), w) .* view(V, :, i)
        end
        β[j] = norm(w)
        V[:, j+1] = w / β[j]
    end
    return eigvals(SymTridiagonal(α, β[1:k-1]))  # Ritz values
end
# shift-and-invert: an operator whose "product" is a solve with a factorization of A
struct InverseOp{F}
    F::F
    n::Int
end
Base.size(S::InverseOp, i...) = (S.n, S.n)[i...]
LinearAlgebra.mul!(y, S::InverseOp, x) = (copyto!(y, x); y .= S.F \ y; y)   # solve with a plain Vector

n = 60
L1 = spdiagm(-1 => ones(n - 1), 0 => fill(-2.0, n), 1 => ones(n - 1))
A = -(kron(sparse(1.0I, n, n), L1) + kron(L1, sparse(1.0I, n, n)))      # 3600 × 3600
for k in (20, 50, 100)
    println("plain Lanczos,  k = ", lpad(k, 3), ": lowest Ritz values ", round.(lanczos(A, k)[1:3]; sigdigits=6))
end
S = InverseOp(cholesky(A), n^2)
for k in (10, 20, 30)
    λ = sort(1 ./ lanczos(S, k))               # eigenvalues of A⁻¹ are 1/λ: the largest give the lowest λ
    println("shift-invert,   k = ", lpad(k, 3), ": lowest values      ", round.(λ[1:4]; sigdigits=6))
end
exact = sort([4 - 2cos(i * π / (n + 1)) - 2cos(j * π / (n + 1)) for i in 1:3 for j in 1:3])[1:4]
println("exact (with multiplicity):                    ", round.(exact; sigdigits=6))
```

Plain Lanczos converges slowly at the bottom of the Laplacian's spectrum: the lowest eigenvalues are tiny and crowded compared with the spectrum's width of 8, and even after 100 steps the lowest Ritz value is far off. **Shift-and-invert** fixes that: Lanczos is applied to A⁻¹ (each "product" is a solve with the Cholesky factor computed once), whose largest eigenvalues 1/λ are the lowest of A and are well separated. Ten steps give the lowest eigenvalues to about six digits.

Look closely at the multiplicities. The second eigenvalue is **doubly degenerate** (the modes (1,2) and (2,1)), yet after 10 and 20 steps it appears only once. A Krylov space started from one vector contains only one direction of each degenerate eigenspace: the component of the start vector in that eigenspace. The second copy shows up later, seeded by rounding errors, and the k = 20 row even shows a not-yet-converged value (0.0055) between the true ones. To get degeneracies reliably, use a **block** method (several start vectors) or exploit the symmetry that causes the degeneracy. Plain Lanczos *without* reorthogonalisation has the opposite problem: it produces spurious extra copies of converged eigenvalues. Production codes (ARPACK's implicitly restarted Lanczos, KrylovKit's Krylov–Schur) handle both issues and keep the basis small by restarting.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] in CSC format, accessing a column is fast but inserting a new nonzero into an existing matrix is slow
- [x] the number of CG iterations grows roughly like the square root of the condition number
- [ ] a sparse matrix's LU factors are always as sparse as the matrix itself
- [x] CG, GMRES and Lanczos only need the product of the matrix with vectors
- [ ] Jacobi preconditioning greatly speeds up CG on the constant-coefficient Laplacian
> Columns are contiguous in CSC, while insertion shifts the arrays. CG's error bound involves (√κ − 1)/(√κ + 1). Factors suffer fill-in, reduced but not removed by orderings. Krylov methods are matrix-free by nature. For the constant-coefficient Laplacian the diagonal is constant, so Jacobi scaling changes nothing; it helps when the diagonal varies.
:::

## 24.8 In practice: packages

Display only:

```julia norun
using Krylov, IterativeSolvers, KrylovKit, Arpack, IncompleteLU, AlgebraicMultigrid
x, stats = Krylov.cg(A, b; atol=1e-10)                 # CG, MINRES, GMRES, BiCGStab, LSQR, ...
x = IterativeSolvers.gmres(A, b; Pl=ilu(A, τ=0.01))      # GMRES with an incomplete-LU preconditioner
ml = ruge_stuben(A); x = AlgebraicMultigrid.solve(ml, b) # algebraic multigrid
vals, vecs, info = eigsolve(A, 6, :SR)                   # KrylovKit: 6 smallest real eigenvalues
λ, ϕ = eigs(A; nev=6, which=:SM)                         # ARPACK
```

## Exercises

:::exercise Sparse matrix–vector product by hand
Write `spmv!(y, A::SparseMatrixCSC, x)` that computes y = A·x by looping over the CSC arrays directly (`A.colptr`, `A.rowval`, `A.nzval`), without calling `*` or `mul!`. Overwrite `y` (set it to zero first) and return it. Then write `spmv_t!(y, A, x)` computing y = Aᵀx the same way: note that a column of A is a row of Aᵀ, so each output entry is a dot product over one column's stored entries.

```julia starter
using SparseArrays
function spmv!(y, A::SparseMatrixCSC, x)
    y .= Matrix(A) * x
    return y
end
spmv_t!(y, A::SparseMatrixCSC, x) = (y .= Matrix(A)' * x; y)
```

```julia solution
using SparseArrays
function spmv!(y, A::SparseMatrixCSC, x)
    fill!(y, zero(eltype(y)))
    colptr, rowval, nzval = A.colptr, A.rowval, A.nzval
    @inbounds for j in 1:size(A, 2)
        xj = x[j]
        for p in colptr[j]:colptr[j+1]-1       # the stored entries of column j
            y[rowval[p]] += nzval[p] * xj       # scatter: column j contributes x[j] times itself
        end
    end
    return y
end
function spmv_t!(y, A::SparseMatrixCSC, x)
    colptr, rowval, nzval = A.colptr, A.rowval, A.nzval
    @inbounds for j in 1:size(A, 2)
        s = zero(eltype(y))
        for p in colptr[j]:colptr[j+1]-1
            s += nzval[p] * x[rowval[p]]        # gather: a dot product with column j
        end
        y[j] = s
    end
    return y
end
```

```julia tests
using SparseArrays, Random, LinearAlgebra
rng = Xoshiro(3)
A = sprand(rng, 200, 150, 0.05)
x = rand(rng, 150); y = fill(NaN, 200)
@check spmv!(y, A, x) === y
@check_close y A * x tol=1e-12
xt = rand(rng, 200); yt = zeros(150)
@check_close spmv_t!(yt, A, xt) A' * xt tol=1e-12
E = spzeros(5, 4)
@check spmv!(ones(5), E, ones(4)) == zeros(5)
B = sparse([1, 2, 2], [1, 1, 3], [2.0, 3.0, 4.0], 2, 3)
@check spmv!(zeros(2), B, [1.0, 10.0, 100.0]) == [2.0, 403.0]
@check spmv_t!(zeros(3), B, [1.0, 1.0]) == [5.0, 0.0, 4.0]
big = sprand(rng, 20_000, 20_000, 1e-4); xb = rand(rng, 20_000); yb = zeros(20_000)
spmv!(yb, big, xb)
@check (@allocated spmv!(yb, big, xb)) == 0
check_done()
```

**Line by line.** For A·x the loop goes column by column: each stored entry A[i, j] contributes `nzval[p] * x[j]` to `y[i]`, a **scatter** into scattered positions of `y` (which must start at zero, hence `fill!`). For Aᵀ·x the roles swap: entry j of the result is the dot product of column j's stored values with the corresponding entries of x, a **gather** that writes each `y[j]` once. Both touch each stored value exactly once, O(nnz) work. In CSC the transpose product is the more cache-friendly one, since each output entry is accumulated in a register; this is why some codes store Aᵀ instead (or use CSR, the row-wise twin of CSC). The starter converts to a dense matrix, which defeats the purpose and runs out of memory for large matrices.
:::

:::exercise Matrix-free conjugate gradients for a 1D problem
Write a matrix-free operator type `Tridiag1D` for the n×n matrix with `d` on the diagonal and `-1` on both off-diagonals (store only `n` and `d`), implementing `Base.size` and `LinearAlgebra.mul!(y, A::Tridiag1D, x)`. Then write `cg_solve(A, b; tol=1e-10)` returning `(x, iterations)` using only `mul!`, `dot` and vector operations. The tests apply `cg_solve` to your operator and compare with a direct solve.

```julia starter
using LinearAlgebra
struct Tridiag1D
    n::Int
    d::Float64
end
Base.size(A::Tridiag1D) = (A.n, A.n)
LinearAlgebra.mul!(y, A::Tridiag1D, x) = (y .= A.d .* x; y)
cg_solve(A, b; tol=1e-10) = (b ./ A.d, 1)
```

```julia solution
using LinearAlgebra
struct Tridiag1D
    n::Int
    d::Float64
end
Base.size(A::Tridiag1D) = (A.n, A.n)
function LinearAlgebra.mul!(y, A::Tridiag1D, x)
    n = A.n
    @inbounds for i in 1:n
        s = A.d * x[i]
        i > 1 && (s -= x[i-1])
        i < n && (s -= x[i+1])
        y[i] = s
    end
    return y
end
function cg_solve(A, b; tol=1e-10)
    x = zero(b); r = copy(b); p = copy(r); Ap = similar(b)
    rr = dot(r, r); bn = norm(b)
    for k in 1:10 * length(b)
        mul!(Ap, A, p)
        α = rr / dot(p, Ap)
        x .+= α .* p
        r .-= α .* Ap
        rr_new = dot(r, r)
        sqrt(rr_new) <= tol * bn && return x, k
        p .= r .+ (rr_new / rr) .* p
        rr = rr_new
    end
    return x, 10 * length(b)
end
```

```julia tests
using LinearAlgebra
A = Tridiag1D(200, 2.5)
b = sin.(range(0, 3; length=200))
x, k = cg_solve(A, b)
@check_close x SymTridiagonal(fill(2.5, 200), fill(-1.0, 199)) \ b tol=1e-8
@check k < 60                                    # well conditioned: κ ≤ (2.5 + 2)/(2.5 - 2) = 9
y = zeros(200); mul!(y, A, x)
@check_close y b tol=1e-8
B = Tridiag1D(100, 2.0)                          # the 1D Laplacian: κ ≈ 4100
xb, kb = cg_solve(B, ones(100))
@check_close xb SymTridiagonal(fill(2.0, 100), fill(-1.0, 99)) \ ones(100) tol=1e-6
@check kb <= 100                                 # CG finishes in at most n steps in exact arithmetic
@check size(A) == (200, 200)
check_done()
```

**Line by line.** The operator stores two numbers instead of an n×n matrix; `mul!` applies the three-point stencil with explicit treatment of the two ends. `cg_solve` is the algorithm of 24.4, written against the abstract interface `mul!`, so it works with a sparse matrix, a dense matrix or this operator alike. The first test matrix is diagonally dominant with κ ≤ 9, so CG converges in a few dozen iterations regardless of n; the 1D Laplacian has κ ≈ 4n²/π² ≈ 4100 for n = 100 and needs close to n iterations, matching the theory that CG terminates in at most n steps in exact arithmetic and needs about √κ for a given accuracy. The starter treats the matrix as diagonal.
:::

## Challenge questions

**1.** Why does `A[i, j] = v` inside a loop over all entries of a large `SparseMatrixCSC` take hours, and how should the matrix be built instead?

:::answer Answer
Each assignment of a new nonzero must insert into `rowval` and `nzval` at the right place in column j, shifting every later stored entry, O(nnz) per insertion, so building with N insertions costs O(N·nnz), quadratic. Collect triplets (I, J, V) in three vectors (with `push!`, amortised O(1)) and call `sparse(I, J, V, m, n)` once, which sorts and compresses in O(nnz log nnz) and sums duplicates. Alternatives: `spdiagm` for banded matrices, `kron` for tensor-product structure, or preallocating the sparsity pattern and then filling `nzval` directly.
:::

**2.** CG on your 2D Poisson problem needs 300 iterations at n = 200 and 600 at n = 400. A colleague suggests Jacobi preconditioning. Will it help? What would?

:::answer Answer
No: for a constant-coefficient Laplacian the diagonal is constant (4/h²), so Jacobi preconditioning just rescales the problem and the condition number, hence the iteration count, is unchanged. The iterations grow like n because κ ∝ n². Incomplete Cholesky reduces the constant (roughly halving or thirding the iterations) but keeps the growth; multigrid (geometric or algebraic) makes the iteration count essentially independent of n, so the total cost becomes O(N). For constant coefficients on a rectangle, fast Poisson solvers based on the FFT or the discrete sine transform are also O(N log N) direct methods.
:::

**3.** Lanczos is run for 300 steps without reorthogonalisation on a 10⁶×10⁶ Hamiltonian, and the lowest Ritz value appears three times. Is the ground state threefold degenerate?

:::answer Answer
Not necessarily. In floating-point arithmetic, plain Lanczos loses orthogonality once a Ritz value has converged, and the converged eigenvector re-enters the Krylov basis, producing "ghost" copies of the same eigenvalue. To decide, use (selective or full) reorthogonalisation, or check whether the copies have genuinely independent Ritz vectors, or restart with a different random vector (a true degeneracy appears regardless, and in a symmetry sector a block method is cleaner). Physically, check the symmetries: degeneracies usually have a reason, such as spin or lattice symmetry.
:::

## Module project: electrostatics in a box

**Goal.** Solve the 2D Poisson equation −∇²φ = ρ in the unit square with φ = 0 on the boundary (a grounded metal box), for a charge distribution of two opposite Gaussian blobs (a dipole), on an n×n interior grid with spacing h = 1/(n + 1). The discrete system is (−L₂/h²)·φ = ρ.

1. Assemble the matrix with `kron`, and solve it with the sparse Cholesky factorization, with CG, and with CG preconditioned by an **incomplete Cholesky** factorization you write yourself (zero fill-in, IC(0)).
2. Compare time and iterations for n = 30, 60, 90, and check that all three solutions agree.
3. Check the physics: the potential should be antisymmetric about the mid-line and, for the discrete problem, Gauss's law should hold exactly: the sum over the grid of −∇²φ times h² equals the total charge.
4. Compute the lowest vibration modes of a square drum (eigenvalues of −∇² with the same boundary conditions) with shift-and-invert Lanczos, and compare with the exact continuum values π²(m² + k²), paying attention to degeneracies.

:::answer Full solution with line-by-line explanation
```julia heavy
using SparseArrays, LinearAlgebra, Random

fix(x, d) = round(x; digits=d)

function neg_laplacian(n)
    h = 1 / (n + 1)
    L1 = spdiagm(-1 => ones(n - 1), 0 => fill(-2.0, n), 1 => ones(n - 1))
    Id = sparse(1.0I, n, n)
    return -(kron(Id, L1) + kron(L1, Id)) / h^2, h
end
function charge(n)
    h = 1 / (n + 1)
    ρ = zeros(n, n)
    for j in 1:n, i in 1:n
        x, y = i * h, j * h
        ρ[i, j] = 100 * (exp(-((x - 0.35)^2 + (y - 0.5)^2) / 0.005) - exp(-((x - 0.65)^2 + (y - 0.5)^2) / 0.005))
    end
    return vec(ρ)
end

"Zero-fill incomplete Cholesky: L has the sparsity of tril(A)."
function ic0(A::SparseMatrixCSC)
    L = sparse(tril(A))
    n = size(L, 1)
    cp, rv, nz = L.colptr, L.rowval, L.nzval
    for k in 1:n
        pk = cp[k]                                  # the diagonal is the first stored entry of column k
        nz[pk] = sqrt(nz[pk])
        for p in pk+1:cp[k+1]-1
            nz[p] /= nz[pk]                         # scale column k below the diagonal
        end
        for p in pk+1:cp[k+1]-1                     # update later columns j, only where L already has entries
            j = rv[p]; ljk = nz[p]
            q = cp[j]
            for pp in p:cp[k+1]-1
                i = rv[pp]
                while q < cp[j+1] && rv[q] < i
                    q += 1
                end
                if q < cp[j+1] && rv[q] == i
                    nz[q] -= nz[pp] * ljk
                end
            end
        end
    end
    return LowerTriangular(L)
end

function pcg(A, b, Minv!; tol=1e-8, maxiter=10_000)
    x = zero(b); r = copy(b)
    z = similar(b); Minv!(z, r)
    p = copy(z); rz = dot(r, z); bn = norm(b); Ap = similar(b)
    for k in 1:maxiter
        mul!(Ap, A, p)
        α = rz / dot(p, Ap)
        x .+= α .* p; r .-= α .* Ap
        norm(r) < tol * bn && return x, k
        Minv!(z, r)
        rz_new = dot(r, z)
        p .= z .+ (rz_new / rz) .* p
        rz = rz_new
    end
    return x, maxiter
end

noprec!(z, r) = copyto!(z, r)                      # no preconditioning
icprec(L) = (z, r) -> (z .= L' \ (L \ r))           # apply (L Lᵀ)⁻¹ by two triangular solves
println("    n  unknowns  Cholesky ms   CG its  CG ms   IC-PCG its  PCG ms (incl. setup)   max difference")
for n in (30, 60, 90)
    A, h = neg_laplacian(n)
    ρ = charge(n)
    if n == 30                                                # compile everything before timing
        cholesky(A) \ ρ; pcg(A, ρ, noprec!); pcg(A, ρ, icprec(ic0(A)))
    end
    td = @elapsed φd = cholesky(A) \ ρ
    tc = @elapsed (φc, kc) = pcg(A, ρ, noprec!)
    tp = @elapsed (φp, kp) = pcg(A, ρ, icprec(ic0(A)))
    diff = max(maximum(abs.(φc - φd)), maximum(abs.(φp - φd))) / maximum(abs.(φd))
    println(lpad(n, 5), lpad(n^2, 10), lpad(fix(td * 1e3, 1), 12), lpad(kc, 9), lpad(fix(tc * 1e3, 1), 8),
            lpad(kp, 12), lpad(fix(tp * 1e3, 1), 10), "              ", round(diff; sigdigits=2))
end

# ---- physics checks on the n = 60 solution ----
n = 60
A, h = neg_laplacian(n)
ρ = charge(n)
φ = reshape(cholesky(A) \ ρ, n, n)
println("\nantisymmetry about x = 1/2: max |φ(x, y) + φ(1-x, y)| = ", round(maximum(abs.(φ .+ φ[end:-1:1, :])); sigdigits=2))
println("Gauss's law: Σ(-∇²φ)·h² = ", round(sum(A * vec(φ)) * h^2; sigdigits=4), ",  total charge Σρ·h² = ", round(sum(ρ) * h^2; sigdigits=4))
imax = argmax(φ)
println("potential maximum ", fix(maximum(φ), 4), " at (x, y) = ", (fix(imax[1] * h, 3), fix(imax[2] * h, 3)), " — near the positive blob at (0.35, 0.5)")

# ---- vibration modes of a square drum by shift-and-invert Lanczos ----
function lanczos(A, k; rng=Xoshiro(1))
    m = size(A, 1)
    V = zeros(m, k + 1); α = zeros(k); β = zeros(k)
    v = randn(rng, m); V[:, 1] = v / norm(v)
    w = similar(v)
    for j in 1:k
        mul!(w, A, view(V, :, j))
        α[j] = dot(w, view(V, :, j))
        w .-= α[j] .* view(V, :, j)
        j > 1 && (w .-= β[j-1] .* view(V, :, j - 1))
        for i in 1:j
            w .-= dot(view(V, :, i), w) .* view(V, :, i)
        end
        β[j] = norm(w); V[:, j+1] = w / β[j]
    end
    return eigvals(SymTridiagonal(α, β[1:k-1]))
end
struct InverseOp{F}
    F::F
    n::Int
end
Base.size(S::InverseOp, i...) = (S.n, S.n)[i...]
LinearAlgebra.mul!(y, S::InverseOp, x) = (copyto!(y, x); y .= S.F \ y; y)   # solve with a plain Vector
λ = sort(1 ./ lanczos(InverseOp(cholesky(A), n^2), 30))[1:6]
exact = [2, 5, 5, 8, 10, 10] .* π^2            # π²(m² + k²): (1,1); (1,2),(2,1); (2,2); (1,3),(3,1)
println("\ndrum modes (eigenvalues of -∇²), shift-invert Lanczos, 30 steps, 3600 unknowns:")
println("  Lanczos:   ", fix.(λ, 2))
println("  continuum: ", fix.(exact, 2))
```

**Results.** All three solvers agree to about 10⁻⁸ relative difference, the CG tolerance. Sparse Cholesky is fastest at these 2D sizes. Plain CG's iteration count grows in proportion to n (about 150, 300, 450), as κ ∝ n² predicts. The IC(0) preconditioner cuts the iterations by a factor of about three, though each iteration costs more (two sparse triangular solves) and the factorization adds setup time. The potential is antisymmetric about the mid-line to rounding error, it peaks near the positive charge, and the discrete Gauss's law holds to rounding error. (The total charge is zero for a dipole; the check confirms that the solve reproduces ρ, not just its integral, because Σ(A·φ) = Σρ entry by entry.) The lowest distinct drum eigenvalues from shift-and-invert Lanczos agree with π²(m² + k²) to within the discretisation error (they lie slightly below the continuum values, by about 0.1 % for the lowest mode and more for higher modes, whose wavelengths are resolved by fewer grid points). As discussed in 24.7, a single-vector Krylov method reports each degenerate pair, such as (1,2)/(2,1), once.

**Line by line.**

- `neg_laplacian` divides by h² so that the matrix approximates −∇² itself, making the eigenvalues comparable with the continuum ones.
- `charge` evaluates two Gaussians of opposite sign; `vec` turns the n×n grid into the vector ordering used by `kron` (x fastest), which matches `reshape` back to a grid.
- `ic0` performs the Cholesky elimination but only updates entries that already exist in the lower triangle of A, discarding fill-in. Within column k it walks the stored rows; for each pair of stored entries (i, k) and (j, k) with i ≥ j, it subtracts L[i,k]·L[j,k] from L[i,j] if that position exists, found by advancing a pointer `q` along the sorted row indices of column j. Wrapping the result in `LowerTriangular` makes `L \ r` a sparse forward substitution and `L' \ z` a back substitution.
- `pcg` is the preconditioned CG of 24.5, with the preconditioner given as a function, so the same code runs unpreconditioned (`copyto!`) and with IC(0).
- The first loop iteration also compiles the solvers before timing. The PCG time includes building the incomplete factorization, a fair comparison.
- `lanczos` is the routine of 24.7, with full reorthogonalisation, applied to the `InverseOp` wrapper around the Cholesky factorization: each step is two sparse triangular solves.
- `noprec!` and `icprec` are defined once, outside the loop, so the compiled `pcg` specialisations are reused: an anonymous function written inside a loop body has the same type on every pass, but a second, textually different one would be compiled separately.
:::
