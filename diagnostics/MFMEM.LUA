--[[
@title M-Film heap snapshot
@chdk_version 1.5.0
]]
local build = get_buildinfo()
if build.platform ~= "ixus285_elph360hs" or build.platsub ~= "100c"
    or build.platformid ~= 12989 then
    print("Unexpected camera/build")
    return
end

-- Sample before printing. CHDK returns false for a disabled pool and
-- omits unavailable fields. Leave each page visible until a key click.
local system = get_meminfo("system")
local aram = get_meminfo("aram")
local exmem = get_meminfo("exmem")

local function show(name, pool)
    cls()
    print(name .. " heap (bytes)")
    if pool then
        print("Free " .. tostring(pool.free_size or "?"))
        print("Largest " .. tostring(pool.free_block_max_size or "?"))
    else
        print("Unavailable")
    end
    print("Click SET")
    repeat wait_click(500) until is_key("set")
end

print(build.platform, build.platsub)
print(build.build_number, build.build_revision)
print("Click SET")
repeat wait_click(500) until is_key("set")
show("System", system)
show("ARAM", aram)
show("EXMEM", exmem)
