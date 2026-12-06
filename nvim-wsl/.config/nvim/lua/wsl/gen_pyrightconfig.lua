local function read_env_file(path)
  local env = {}
  local file = io.open(path, "r")
  if not file then
    error("Could not open env file at: " .. path)
  end

  for line in file:lines() do
    line = line:gsub("\r", "")
    local key, val = line:match("^([A-Z_]+)%s*=%s*(.+)$")
    if key and val then
      env[key] = val
    end
  end

  file:close()
  return env
end

local env = read_env_file(os.getenv("HOME") .. "/.local_env_info")

local json_template = [[
{
  "typeCheckingMode": "basic",
  "reportMissingImports": true,
  "reportMissingModuleSource": true,
  "useLibraryCodeForTypes": true,
  "stubPath": "/home/%s/.nvim_stub_overrides",
  "executionEnvironments": [
    {
      "root": "/home/%s/projects/%s",
      "extraPaths": ["/home/%s/.nvim_stub_overrides"],
      "pythonVersion": "3.12"
    }
  ]
}
]]

local content = string.format(json_template, env.WSL_USER, env.WSL_USER, env.PROJECT_ROOT, env.WSL_USER)

local out_path = string.format("/home/%s/projects/%s/pyrightconfig.json", env.WSL_USER, env.PROJECT_ROOT)
local file = io.open(out_path, "w")
assert(file, "Failed to open pyrightconfig.json for writing")
file:write(content)
file:close()
