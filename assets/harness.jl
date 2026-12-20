# ---------------- Julia Mastery test harness ----------------
# Included before your code and the tests.  Each check prints one marker line that the page turns into ✓ / ✗.
#   @check cond                    cond must be true
#   @check_eq got expected         got == expected  (isequal for NaN and missing)
#   @check_close got expected tol  |got - expected| <= tol, element-wise for arrays (tol defaults to 1e-9)
#   @check_throws ExceptionType expr   expr must throw an exception of that type
#   check_done()                   prints the summary line (the last line of every test file)
module CMCheck
const NPASS = Ref(0)
const NFAIL = Ref(0)
oneline(s) = replace(String(s), r"\s*\n\s*" => "; ")
function short(x)
    s = try
        repr(x; context = :limit => true)
    catch
        "<" * string(typeof(x)) * ">"
    end
    s = oneline(s)
    length(s) > 220 ? first(s, 220) * "…" : s
end
function errmsg(e)
    s = try
        sprint(showerror, e)
    catch
        string(typeof(e))
    end
    s = oneline(s)
    length(s) > 220 ? first(s, 220) * "…" : s
end
function report(ok::Bool, label, msg = "")
    if ok
        NPASS[] += 1
        print("\n@@CM:PASS@@", oneline(label), "\n")
    else
        NFAIL[] += 1
        print("\n@@CM:FAIL@@", oneline(label), "@@", oneline(msg), "\n")
    end
    flush(stdout)
    nothing
end
function close_enough(got, expected, tol)
    if got isa AbstractArray || expected isa AbstractArray
        size(got) == size(expected) || return false, "size $(size(got)), expected size $(size(expected))"
        d = maximum(abs.(got .- expected); init = 0.0)
        return d <= tol, "largest difference $(short(d)) exceeds tolerance $(short(tol))"
    end
    d = abs(got - expected)
    return d <= tol, "got $(short(got)), expected $(short(expected)) (difference $(short(d)), tolerance $(short(tol)))"
end
end # module CMCheck

macro check(ex)
    label = string(ex)
    quote
        local ok, msg
        try
            local v = $(esc(ex))
            ok = v === true
            msg = v === false ? "condition is false" : "expected true, got " * CMCheck.short(v)
        catch e
            ok, msg = false, "threw " * CMCheck.errmsg(e)
        end
        CMCheck.report(ok, $label, msg)
    end
end

macro check_eq(got, expected)
    label = string(got, " == ", expected)
    quote
        local ok, msg
        try
            local g = $(esc(got))
            local x = $(esc(expected))
            ok = isequal(g, x) || (g == x) === true
            msg = "got " * CMCheck.short(g) * ", expected " * CMCheck.short(x)
        catch e
            ok, msg = false, "threw " * CMCheck.errmsg(e)
        end
        CMCheck.report(ok, $label, msg)
    end
end

macro check_close(got, expected, tol = 1e-9)
    label = string(got, " ≈ ", expected, " (±", tol, ")")
    quote
        local ok, msg
        try
            ok, msg = CMCheck.close_enough($(esc(got)), $(esc(expected)), $(esc(tol)))
        catch e
            ok, msg = false, "threw " * CMCheck.errmsg(e)
        end
        CMCheck.report(ok, $label, msg)
    end
end

macro check_throws(T, ex)
    label = string(ex, " throws ", T)
    quote
        local ok, msg
        try
            $(esc(ex))
            ok, msg = false, "no exception was thrown"
        catch e
            ok = e isa $(esc(T))
            msg = "threw " * CMCheck.errmsg(e) * " instead"
        end
        CMCheck.report(ok, $label, msg)
    end
end

check_done() = (print("\n@@CM:END@@", CMCheck.NPASS[], "/", CMCheck.NPASS[] + CMCheck.NFAIL[], "\n"); flush(stdout); nothing)
