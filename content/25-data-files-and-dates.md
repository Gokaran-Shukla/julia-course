---
title: Data, Files and Dates
part: Part V · Data and Interoperability
focus: ★★ Important
time: 7 h
summary: Getting data in and out — files and IO streams (open/do, read, write, eachline, IOBuffer), the filesystem (paths, mkpath, readdir, walkdir, temporary files); text formats (delimited files with DelimitedFiles, writing a robust CSV parser, TOML configuration); binary formats (raw arrays with write/read!, memory-mapped files, Serialization) and integrity checks with SHA; missing data and the `missing` value; Dates and times (Date, DateTime, periods, ranges, formatting and parsing, rounding); the package landscape (CSV.jl, DataFrames.jl, Arrow, HDF5, JLD2). Project: a sensor-log pipeline — parse a messy timestamped CSV with malformed lines and gaps, aggregate it per hour, and write a summary, a TOML report and a verified binary checkpoint.
---

Scientific work is half computation and half data handling: reading instrument output, parsing logs, writing results that someone (often you, a year later) can read back. Julia's standard library covers the essentials, and this module shows how to use it carefully. Each example writes into a fresh temporary directory, so it runs anywhere, including the online runner.

## 25.1 Files and streams

`open(f, path, mode)` with a `do` block opens a file, passes the stream to the block, and closes it even if an error occurs. Everything that reads or writes text works on any `IO` stream: a file, `stdout`, a network socket, or an in-memory `IOBuffer`.

```julia
dir = mktempdir()                               # a fresh temporary directory, removed at exit
path = joinpath(dir, "notes.txt")
open(path, "w") do io                           # "w" write, "a" append, "r" read (the default)
    println(io, "first line")
    println(io, "x = ", 42)
    print(io, "no newline at the end")
end
println(read(path, String))                     # the whole file as one string
println("---")
for (k, line) in enumerate(eachline(path))      # lazily, one line at a time, newline removed
    println(k, ": ", line)
end
println("size: ", filesize(path), " bytes, exists: ", isfile(path))
lines = readlines(path)                         # all lines into a Vector{String}
println(length(lines), " lines; last one: ", repr(lines[end]))
buf = IOBuffer()                                # an in-memory stream
print(buf, "π ≈ ", round(π; digits=4))
println(String(take!(buf)))                     # take! empties the buffer and returns its bytes
```

`eachline` streams through files of any size in constant memory, which matters for multi-gigabyte logs. The filesystem functions mirror the shell: `joinpath`, `dirname`, `basename`, `splitext`, `mkpath`, `readdir`, `walkdir`, `cp`, `mv`, `rm`, `isdir`, `filesize`, `mtime`. Always build paths with `joinpath`, never by gluing strings with `/`, so code also works on Windows.

```julia
root = mktempdir()
for (sub, name) in (("run1", "a.dat"), ("run1", "b.log"), ("run2/raw", "c.dat"))
    mkpath(joinpath(root, sub))                 # creates intermediate directories too
    write(joinpath(root, sub, name), "data")
end
println(readdir(root))
for (dirpath, dirs, files) in walkdir(root)
    for f in files
        endswith(f, ".dat") && println(relpath(joinpath(dirpath, f), root))
    end
end
println(splitext("result_2026.csv"), "  ", basename("/data/run1/a.dat"), "  ", dirname("/data/run1/a.dat"))
```

## 25.2 Text formats: delimited files and CSV

For plain numeric tables, the `DelimitedFiles` standard library reads and writes delimited text:

```julia
using DelimitedFiles
dir = mktempdir()
A = [1.0 2.5 3.0; 4.0 5.5 6.0]
writedlm(joinpath(dir, "m.tsv"), A)                     # tab-separated by default
writedlm(joinpath(dir, "m.csv"), A, ',')
B = readdlm(joinpath(dir, "m.csv"), ',')                # Matrix{Float64}
println(B == A)
data, header = readdlm(IOBuffer("t,signal\n0.0,1.5\n0.1,1.7\n0.2,1.6\n"), ','; header=true)
println(header, "  ", data[:, 2])
```

Real-world CSV files are messier: quoted fields containing commas, missing values, a few malformed lines, mixed types per column. For serious work use **CSV.jl** (fast, multithreaded, type-inferring) together with **DataFrames.jl**. But it is worth knowing how a robust parser works, because sooner or later you meet a format no library handles. The key rule is: **never trust the input**. Parse with `tryparse` (which returns `nothing` instead of throwing), count and report the bad lines, and represent absent values explicitly.

## 25.3 Missing data

Julia represents an absent value with `missing`, of type `Missing`. It **propagates**: any arithmetic with `missing` gives `missing`, so a forgotten gap can't silently turn into a number. Comparisons give `missing` too, and `if missing` is an error. You decide explicitly what to do:

```julia
using Statistics
x = [1.2, missing, 3.4, 2.0, missing]
println(eltype(x))                              # Union{Missing, Float64}, stored efficiently inline
println(sum(x), "   ", 1 + missing, "   ", missing == missing, "   ", ismissing(x[2]))
println("mean of the present values: ", mean(skipmissing(x)))
println("count present: ", count(!ismissing, x))
println(coalesce.(x, 0.0))                      # replace missing by a default
println(collect(skipmissing(x)))
println(isequal(missing, missing), "  ", missing === missing)   # isequal and === treat missing as a value
```

`skipmissing` is a lazy iterator, so `mean(skipmissing(x))` allocates nothing. Use `missing` for "the value exists but we don't know it" (a sensor dropout) and `nothing` for "there is no value" (a search that found nothing, Module 11).

## 25.4 Dates and times

The `Dates` standard library provides `Date` (a day), `DateTime` (millisecond precision), `Time`, and **periods** (`Day`, `Hour`, `Minute`, `Month`, …) with calendar-aware arithmetic.

```julia
using Dates
d = Date(2026, 12, 20)
println(d, "  ", dayname(d), "  day of year ", dayofyear(d), "  week ", week(d))
println(d + Day(12), "   ", d + Month(2), "   ", lastdayofmonth(d), "   ", firstdayofweek(d))
t = DateTime(2026, 12, 20, 21, 30, 15)
println(t + Hour(5), "   ", t - Minute(90))
Δ = DateTime(2027, 1, 1) - t                       # a Millisecond period
println(Δ, " = ", canonicalize(Δ))                  # human-readable: days, hours, minutes, ...
println("days until 2027: ", Dates.value(Date(2027, 1, 1) - d))
println(Date(2027, 1, 31) + Month(1), "   (month arithmetic clamps to the last valid day)")
fmt = dateformat"dd/mm/yyyy HH:MM"
s = Dates.format(t, fmt)
println(s, "  →  ", DateTime(s, fmt))               # format and parse with the same pattern
println(collect(Date(2026, 12, 28):Day(2):Date(2027, 1, 5)))   # date ranges
println(floor(t, Hour), "   ", round(t, Minute(15)))           # rounding to a resolution
println("weekdays in that range: ", count(x -> dayofweek(x) <= 5, Date(2026, 12, 28):Day(1):Date(2027, 1, 8)))
```

Two practical rules. **Parse with an explicit format**: guessing whether "03/04/2026" means March or April is how data gets corrupted. And **store timestamps in UTC**: the standard `Dates` types carry no time zone. When local time matters, use the TimeZones.jl package and convert at the edges of your program.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] `1.5 + missing` is `missing`, so a gap in the data can't silently become a number
- [x] `mean(skipmissing(x))` averages only the present values without allocating a new array
- [ ] `missing == missing` is `true`
- [x] `Date(2027, 1, 31) + Month(1)` is `2027-02-28`
- [ ] `open(path, "w") do io … end` leaves the file open if the block throws an error
> Missing values propagate through arithmetic and comparisons (`missing == missing` is `missing`; use `isequal` or `ismissing`). `skipmissing` is a lazy iterator. Month arithmetic clamps to the last day of the month. The `do` form of `open` closes the file in a `finally` clause, whatever happens in the block.
:::

## 25.5 Configuration with TOML

**TOML** is a simple, unambiguous configuration format, and the format of Julia's own `Project.toml` (Module 12). The `TOML` standard library parses it into a `Dict` and prints a `Dict` back:

```julia
using TOML
cfg_text = """
title = "Ising run"
seed = 1234

[lattice]
L = 32
boundary = "periodic"

[temperatures]
values = [2.0, 2.269, 2.5]
"""
cfg = TOML.parse(cfg_text)
println(cfg["title"], ": L = ", cfg["lattice"]["L"], ", T = ", cfg["temperatures"]["values"])
cfg["lattice"]["L"] = 64
cfg["finished"] = true
TOML.print(stdout, cfg; sorted=true)
```

Reading parameters from a file rather than editing constants in the code makes runs reproducible: save the configuration next to the results.

## 25.6 Binary data, checksums and serialization

Text is readable but slow and bulky: a `Float64` printed in full takes 18–24 characters instead of 8 bytes, and printing then parsing it back can be lossy if you round. For large numeric arrays write the raw bytes. `write(io, A)` writes an array's memory; `read!(io, B)` fills a preallocated array. A **memory-mapped** file (`Mmap.mmap`) lets you treat a huge file as an array without reading it all into memory.

```julia
using Mmap, SHA
dir = mktempdir()
path = joinpath(dir, "field.bin")
A = [sin(i * j / 100) for i in 1:500, j in 1:400]
open(path, "w") do io
    write(io, Int64(size(A, 1)), Int64(size(A, 2)))      # a tiny header: the dimensions
    write(io, A)                                          # then the raw Float64 data
end
println("file size: ", filesize(path), " bytes (= 16 + 8 × ", length(A), ")")
B = open(path) do io
    m, n = read(io, Int64), read(io, Int64)
    read!(io, Matrix{Float64}(undef, m, n))
end
println("round trip exact: ", A == B)
M = open(path) do io                                      # map the data part of the file as a matrix
    seek(io, 16)
    Mmap.mmap(io, Matrix{Float64}, (500, 400))
end
println("memory-mapped element [123, 45] = ", M[123, 45], " = ", A[123, 45])
println("SHA-256: ", bytes2hex(open(sha256, path))[1:16], "…")
```

The raw format is fast and exact, but it has no description of itself, and its byte order is the machine's (little-endian everywhere today). A **checksum** such as SHA-256 detects corruption or tampering: store it with the file and compare after copying.

For arbitrary Julia objects (structs, dictionaries, nested containers) the `Serialization` standard library writes and reads them in one call:

```julia
using Serialization
struct RunResult
    name::String
    params::Dict{String,Float64}
    energies::Vector{Float64}
end
r = RunResult("test", Dict("T" => 2.269, "J" => 1.0), [-1.41, -1.42, -1.40])
path = joinpath(mktempdir(), "run.jls")
serialize(path, r)
r2 = deserialize(path)
println(typeof(r2), "  ", r2.params["T"], "  ", r2.energies == r.energies)
```

`Serialization` is perfect for checkpoints and caches within one project, but its format can change between Julia versions and it can only be read back where the same types are defined. **Never deserialize files from untrusted sources**: deserialization can construct arbitrary objects. For archival data use a documented, self-describing format: HDF5 (HDF5.jl), JLD2 (an HDF5-compatible Julia format), Arrow or Parquet for tables, NetCDF for climate data.

## 25.7 In practice: tables with DataFrames

Display only (packages):

```julia norun
using CSV, DataFrames, Statistics, Dates
df = CSV.read("measurements.csv", DataFrame; dateformat="yyyy-mm-dd HH:MM:SS", missingstring="NA")
describe(df)
df.hour = floor.(df.time, Hour)
hourly = combine(groupby(df, :hour), :temperature => mean ∘ skipmissing => :T_mean, nrow => :n)
filter!(row -> row.n >= 10, hourly)
CSV.write("hourly.csv", hourly)
```

DataFrames.jl offers the split–apply–combine operations of pandas or dplyr, with Julia speed; the project below builds the same pipeline by hand from the standard library, so you understand what such a call does.

## Exercises

:::exercise A robust CSV line splitter
Write `split_csv_line(line)` that splits one line of CSV into a `Vector{String}` of fields, following the common rules: fields are separated by commas; a field may be enclosed in double quotes, in which case it may contain commas, and a doubled quote `""` inside a quoted field stands for one `"`; surrounding quotes are removed. Empty fields are empty strings. (No multi-line fields.)

```julia starter
split_csv_line(line) = String.(split(line, ','))
```

```julia solution
function split_csv_line(line::AbstractString)
    fields = String[]
    buf = IOBuffer()
    inquotes = false
    chars = collect(line)
    i = 1
    while i <= length(chars)
        c = chars[i]
        if inquotes
            if c == '"'
                if i < length(chars) && chars[i+1] == '"'   # an escaped quote
                    write(buf, '"'); i += 1
                else
                    inquotes = false                        # closing quote
                end
            else
                write(buf, c)
            end
        elseif c == '"'
            inquotes = true
        elseif c == ','
            push!(fields, String(take!(buf)))
        else
            write(buf, c)
        end
        i += 1
    end
    push!(fields, String(take!(buf)))                       # the last field
    return fields
end
```

```julia tests
@check_eq split_csv_line("a,b,c") ["a", "b", "c"]
@check_eq split_csv_line("1,\"Smith, John\",3.5") ["1", "Smith, John", "3.5"]
@check_eq split_csv_line("x,,z,") ["x", "", "z", ""]
@check_eq split_csv_line("\"He said \"\"hi\"\"\",ok") ["He said \"hi\"", "ok"]
@check_eq split_csv_line("") [""]
@check_eq split_csv_line("\"\",\"a,b\"") ["", "a,b"]
@check_eq split_csv_line("café,naïve") ["café", "naïve"]
check_done()
```

**Line by line.** The parser is a small **state machine** with one bit of state, `inquotes`. Outside quotes, a comma ends the current field and a quote starts a quoted section; inside quotes, everything is literal except a quote, which either ends the section or, when doubled, stands for a single quote character. Characters accumulate in an `IOBuffer`, and `take!` returns the field and empties the buffer for the next one. Iterating over `collect(line)` (a vector of `Char`s) rather than byte indices keeps multi-byte UTF-8 characters such as `é` intact (Module 4). The final `push!` is needed because the last field isn't followed by a comma. The starter's plain `split` breaks quoted fields that contain commas and keeps the quotes.
:::

:::exercise Business days between dates
Write `business_days(d1, d2; holidays=Date[])` that counts the working days (Monday to Friday, excluding the given holidays) in the inclusive range from `d1` to `d2`. If `d2 < d1`, return 0. Then write `add_business_days(d, n; holidays=Date[])` that returns the date `n ≥ 0` working days after `d` (if `n == 0`, return `d` itself if it is a working day, otherwise the next working day).

```julia starter
using Dates
business_days(d1, d2; holidays=Date[]) = Dates.value(d2 - d1) + 1
add_business_days(d, n; holidays=Date[]) = d + Day(n)
```

```julia solution
using Dates
isworking(d, holidays) = dayofweek(d) <= 5 && !(d in holidays)
function business_days(d1::Date, d2::Date; holidays=Date[])
    d2 < d1 && return 0
    hs = Set(holidays)
    return count(d -> isworking(d, hs), d1:Day(1):d2)
end
function add_business_days(d::Date, n::Integer; holidays=Date[])
    hs = Set(holidays)
    while !isworking(d, hs)              # start on a working day
        d += Day(1)
    end
    while n > 0
        d += Day(1)
        isworking(d, hs) && (n -= 1)
    end
    return d
end
```

```julia tests
using Dates
@check business_days(Date(2026, 12, 21), Date(2026, 12, 27)) == 5          # Monday to Sunday
xmas = [Date(2026, 12, 25), Date(2027, 1, 1)]
@check business_days(Date(2026, 12, 21), Date(2027, 1, 3); holidays=xmas) == 8
@check business_days(Date(2026, 12, 26), Date(2026, 12, 27)) == 0          # a weekend
@check business_days(Date(2026, 12, 22), Date(2026, 12, 21)) == 0
@check add_business_days(Date(2026, 12, 24), 1; holidays=xmas) == Date(2026, 12, 28)
@check add_business_days(Date(2026, 12, 26), 0) == Date(2026, 12, 28)
@check add_business_days(Date(2026, 12, 21), 10; holidays=xmas) == Date(2027, 1, 6)
@check business_days(Date(2026, 1, 1), Date(2026, 12, 31)) == 261
check_done()
```

**Line by line.** `dayofweek` returns 1 for Monday through 7 for Sunday, so working days are those ≤ 5 and not in the holiday set (a `Set` makes the membership test O(1), Module 5). `d1:Day(1):d2` is a range of dates, and `count` with a predicate counts the working ones without building an array. `add_business_days` first moves forward to a working day if necessary, then steps one day at a time, decrementing `n` only on working days. Stepping day by day is simple and fast enough for any realistic range; a closed-form version would count whole weeks first. The starter counts calendar days and ignores weekends and holidays.
:::

## Challenge questions

**1.** A colleague saves simulation results with `println(io, x)` for each `Float64` and reads them back with `parse(Float64, line)`. Are the values recovered exactly? What changes if they write `round(x; digits=6)` to save space?

:::answer Answer
Yes: Julia prints the shortest decimal string that parses back to exactly the same `Float64` (the "round-trip" guarantee of its float printing), so `parse(Float64, string(x)) == x`. Rounding to six digits destroys that: the saved values differ from the computed ones by up to 5·10⁻⁷, which may be harmless for plotting but corrupts checkpoints, restarts and any comparison expecting identical numbers. For large arrays, raw binary `write`/`read!` (or HDF5) is both exact and several times smaller and faster than text.
:::

**2.** Why does the CSV parser in the project count and skip malformed lines instead of throwing an error at the first one? When would throwing be the better choice?

:::answer Answer
For logs from instruments or long runs, a handful of corrupted lines (a truncated write when power failed, a sensor glitch) is normal, and losing the whole dataset to one bad line is worse than excluding it, as long as the exclusion is counted and reported so it can't go unnoticed. Throwing is better when correctness of every record matters more than availability: financial records, configuration files, input whose corruption signals a bug upstream, or when the fraction of bad lines exceeds a threshold (a sign of a format change, not of noise). A good pipeline does both: tolerate a few, fail loudly on many.
:::

**3.** What can go wrong if a data file stores local times like "2026-03-29 02:30" from a European site?

:::answer Answer
Daylight-saving transitions make local time ambiguous or non-existent: on 29 March 2026 clocks in the EU jump from 02:00 to 03:00, so 02:30 never happened locally, and in October one hour occurs twice, so timestamps are ambiguous and naive differences between times are off by an hour. Sorting, resampling per hour and computing rates all break around the transitions. Store UTC (or local time with an explicit offset, as ISO 8601 "2026-03-29T01:30:00Z" or "+01:00"), and convert with TimeZones.jl only for display.
:::

## Module project: a sensor-log pipeline

**Goal.** A weather station writes a CSV log, `timestamp,temperature,humidity`, one line per minute for three days. The log is messy, as real logs are: some readings are `NA`, some lines are truncated, there is an occasional garbage line, and the station was offline for a few hours. Build a pipeline that:

1. generates such a log (into a temporary directory) from a known daily temperature cycle plus noise, with the defects inserted at random;
2. parses it robustly with `eachline`, `split_csv_line`-style splitting and `tryparse`, counting the problems by kind, and stores `missing` for `NA` values;
3. aggregates per hour with `floor(t, Hour)`: mean temperature and humidity of the present values, number of readings, and flags hours with less than 80 % coverage;
4. writes the hourly summary as CSV, a TOML report with the problem counts and key statistics, and a binary checkpoint of the hourly temperature series with a SHA-256 checksum, then reads everything back and verifies it.

:::answer Full solution with line-by-line explanation
```julia heavy
using Dates, Random, Statistics, TOML, SHA

# ---- 1. generate a messy log ----
function write_log(path; rng=Xoshiro(7))
    t0 = DateTime(2026, 12, 18)
    open(path, "w") do io
        println(io, "timestamp,temperature,humidity")
        for k in 0:3*24*60-1
            t = t0 + Minute(k)
            DateTime(2026, 12, 19, 9) <= t < DateTime(2026, 12, 19, 13) && continue   # station offline
            hours = k / 60
            T = 12 + 6sin(2π * (hours - 9) / 24) + 0.4randn(rng)         # daily cycle, peak at 15:00
            H = 70 - 2.5 * (T - 12) + 2randn(rng)
            u = rand(rng)
            if u < 0.01
                println(io, t, ",NA,", round(H; digits=1))                  # t prints as ISO 8601: 2026-12-18T00:00:00
            elseif u < 0.013
                println(io, string(t)[1:16])                              # truncated line
            elseif u < 0.015
                println(io, "#### sensor reset ####")                     # garbage
            else
                println(io, t, ",", round(T; digits=2), ",", round(H; digits=1))
            end
        end
    end
end

# ---- 2. robust parsing ----
function parse_log(path)
    times = DateTime[]; temps = Union{Missing,Float64}[]; hums = Union{Missing,Float64}[]
    problems = Dict("bad_field_count" => 0, "bad_timestamp" => 0, "bad_number" => 0, "missing_value" => 0)
    for (lineno, line) in enumerate(eachline(path))
        lineno == 1 && continue                                    # header
        f = split(line, ',')
        if length(f) != 3
            problems["bad_field_count"] += 1; continue
        end
        t = tryparse(DateTime, f[1])                               # ISO 8601 is the default format
        if t === nothing
            problems["bad_timestamp"] += 1; continue
        end
        vals = Union{Missing,Float64}[]
        ok = true
        for s in f[2:3]
            if s == "NA"
                push!(vals, missing); problems["missing_value"] += 1
            else
                v = tryparse(Float64, s)
                v === nothing ? (ok = false) : push!(vals, v)
            end
        end
        if !ok
            problems["bad_number"] += 1; continue
        end
        push!(times, t); push!(temps, vals[1]); push!(hums, vals[2])
    end
    return times, temps, hums, problems
end

# ---- 3. hourly aggregation ----
function hourly(times, temps, hums)
    groups = Dict{DateTime,Vector{Int}}()
    for (i, t) in enumerate(times)
        push!(get!(groups, floor(t, Hour), Int[]), i)
    end
    first_h, last_h = floor(minimum(times), Hour), floor(maximum(times), Hour)
    rows = []
    for h in first_h:Hour(1):last_h                              # every hour, including empty ones
        idx = get(groups, h, Int[])
        tp = collect(skipmissing(temps[idx])); hp = collect(skipmissing(hums[idx]))
        push!(rows, (hour=h, T=isempty(tp) ? missing : mean(tp), H=isempty(hp) ? missing : mean(hp),
                     n=length(idx), low_coverage=length(idx) < 48))
    end
    return rows
end

dir = mktempdir()
logpath = joinpath(dir, "station.csv")
write_log(logpath)
println("log: ", countlines(logpath), " lines, ", round(filesize(logpath) / 1024; digits=1), " KiB")

times, temps, hums, problems = parse_log(logpath)
println("parsed ", length(times), " readings; problems: ", join(("$k = $(problems[k])" for k in sort(collect(keys(problems)))), ", "))
rows = hourly(times, temps, hums)
low = filter(r -> r.low_coverage, rows)
println(length(rows), " hours, ", length(low), " with < 80 % coverage: ", join(string.(getfield.(low, :hour)), ", "))

# ---- 4a. hourly CSV ----
csvpath = joinpath(dir, "hourly.csv")
open(csvpath, "w") do io
    println(io, "hour,T_mean,H_mean,n,low_coverage")
    for r in rows
        fmt(x) = ismissing(x) ? "NA" : string(round(x; digits=3))
        println(io, r.hour, ",", fmt(r.T), ",", fmt(r.H), ",", r.n, ",", r.low_coverage)
    end
end

# ---- 4b. TOML report ----
Tvals = collect(skipmissing(getfield.(rows, :T)))
imax = argmax(r -> coalesce(r.T, -Inf), rows)
report = Dict(
    "source" => Dict("file" => basename(logpath), "lines" => countlines(logpath), "readings" => length(times)),
    "problems" => problems,
    "summary" => Dict("hours" => length(rows), "low_coverage_hours" => length(low),
                      "T_mean" => round(mean(Tvals); digits=3), "T_max_hour" => string(imax.hour),
                      "T_max" => round(imax.T; digits=3)),
)
tomlpath = joinpath(dir, "report.toml")
open(io -> TOML.print(io, report; sorted=true), tomlpath, "w")

# ---- 4c. binary checkpoint with checksum ----
binpath = joinpath(dir, "hourly_T.bin")
series = Float64[coalesce(r.T, NaN) for r in rows]             # NaN marks hours without data in the binary file
open(io -> (write(io, Int64(length(series))); write(io, series)), binpath, "w")
digest = bytes2hex(open(sha256, binpath))
write(binpath * ".sha256", digest)

# ---- read everything back and verify ----
back = TOML.parsefile(tomlpath)
println("\nreport.toml: ", back["problems"]["missing_value"], " missing values, T_max = ", back["summary"]["T_max"], " °C at ", back["summary"]["T_max_hour"])
csvback = readlines(csvpath)
println("hourly.csv: ", length(csvback) - 1, " rows, first: ", csvback[2])
@assert bytes2hex(open(sha256, binpath)) == read(binpath * ".sha256", String) "checksum mismatch"
s2 = open(binpath) do io
    n = read(io, Int64); read!(io, Vector{Float64}(undef, n))
end
println("checkpoint verified (SHA-256 ", digest[1:12], "…), identical: ", isequal(s2, series))
for day in unique(Date.(getfield.(rows, :hour)))
    today = filter(r -> Date(r.hour) == day && !ismissing(r.T), rows)
    println(day, ": warmest hour ", Dates.hour(argmax(r -> r.T, today).hour), ":00  (the generating cycle peaks at 15:00)")
end
```

**Results.** The log has about 4080 lines. The parser keeps roughly 4000 readings and reports each defect class: lines with the wrong number of fields (the truncated ones and the garbage lines, which have one field), and about 40 `NA` values, stored as `missing` rather than dropped so the readings still count towards coverage. Unparsable timestamps and numbers would be counted too if present. The hourly aggregation finds 72 hours, of which the four offline hours (19 December, 09:00–12:00) have no data, and their means are `missing`, written as `NA` in the CSV and `NaN` in the binary file. The warmest hour of each day is 14:00 or 15:00 (the hour starting at 14:00 contains readings up to 14:59, close to the 15:00 peak), as built into the generator, and the TOML report, the CSV and the checksummed checkpoint all read back identically.

**Line by line.**

- The generator writes three kinds of defects with small probabilities and skips the offline window entirely, so the gap appears as missing hours rather than bad lines.
- Timestamps are written with plain `println(io, t)`, which prints a `DateTime` in ISO 8601 form (`2026-12-18T00:00:00`), the default format that `DateTime(s)` and `tryparse(DateTime, s)` read back. (Custom formats such as `dateformat"dd/mm/yyyy HH:MM"` work the same way when the data demand them.)
- `parse_log` never throws on bad input. It checks the field count first (`split` is enough here because no field is quoted; the exercise's parser handles the general case), uses `tryparse` for timestamps and `tryparse(Float64, …)` for numbers, and counts each problem class in a `Dict`. `NA` becomes `missing`, so the vectors have element type `Union{Missing,Float64}`.
- `hourly` groups indices by `floor(t, Hour)` with `get!(dict, key, default)`, which inserts an empty vector the first time a key is seen (Module 5). It then walks a complete range of hours, so empty hours appear explicitly with `n = 0` instead of silently vanishing. The means use `skipmissing`; an hour with no present values gets `missing`. Coverage below 48 of 60 readings is flagged.
- The hourly CSV writes `NA` for missing values, a common convention that CSV.jl reads back with `missingstring="NA"`.
- The TOML report nests dictionaries into tables; `argmax(f, rows)` (with a function) returns the element maximising f, and `coalesce` makes missing hours lose.
- The binary file stores a length header and the raw `Float64`s. Because a raw `Float64` array can't hold `missing`, missing hours become `NaN`, and the comparison uses `isequal`, which treats two `NaN`s as equal (`==` doesn't). The SHA-256 digest is stored next to the file and checked before reading.
:::
