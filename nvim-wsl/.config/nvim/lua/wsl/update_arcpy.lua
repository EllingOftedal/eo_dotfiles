local M = {}

function M.setup()
  vim.api.nvim_create_user_command("UpdateArcPy", function()
    local env = require("wsl.env_info")
    local wsl_user = env.WSL_USER

    -- Define source and destination paths
    local src_path = "/mnt/c/ArcGIS_Pro/Resources/ArcPy/arcpy/*"
    local dest_path = "/home/" .. wsl_user .. "/.nvim_stub_overrides/arcpy"

    -- Delete existing directory to start clean
    os.execute("rm -rf " .. dest_path)

    -- Create the destination directory
    os.execute("mkdir -p " .. dest_path)

    -- Copy the ArcPy structure
    local copy_command = string.format("cp -r %s %s", src_path, dest_path)
    local result = os.execute(copy_command)

    if result ~= 0 then
      print("Failed to copy ArcPy stubs.")
      return
    end

    -- Add stub markers
    os.execute("touch " .. dest_path .. "/py.typed")
    os.execute("touch /home/" .. wsl_user .. "/.nvim_stub_overrides/arcpy.pyi")

    print("ArcPy stubs updated in .nvim_stub_overrides.")
  end, {})
end

return M
