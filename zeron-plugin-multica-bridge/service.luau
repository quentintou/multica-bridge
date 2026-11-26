-- Headless Zeron service bridging agent tool calls to multica-bridge.
local zeron = require("./zeron")("multica-bridge")

local function run_bridge(args: { string })
	local res = zeron.run("multica-bridge", args, { timeout = 30 }):await()
	if res.status ~= 0 then
		local err = if res.stderr and res.stderr ~= "" then res.stderr else res.stdout
		error("multica-bridge failed: " .. tostring(err), 0)
	end
	return res.stdout
end

zeron.tool {
	name = "multica_brief",
	run = function(input)
		local args = { "brief" }
		if input and input.workspace and input.workspace ~= "" then
			table.insert(args, "--workspace")
			table.insert(args, tostring(input.workspace))
		end
		if input and input.voice then
			table.insert(args, "--voice")
		end
		return run_bridge(args)
	end,
}

zeron.tool {
	name = "multica_show_issue",
	run = function(input)
		local args = { "show", tostring(input.identifier), "--voice" }
		if input.workspace and input.workspace ~= "" then
			table.insert(args, "--workspace")
			table.insert(args, tostring(input.workspace))
		end
		return run_bridge(args)
	end,
}

zeron.tool {
	name = "multica_create_issue",
	run = function(input)
		local args = {
			"create",
			"--workspace",
			tostring(input.workspace),
			"--title",
			tostring(input.title),
			"--voice",
		}
		if input.description and input.description ~= "" then
			table.insert(args, "--description")
			table.insert(args, tostring(input.description))
		end
		if input.assignee and input.assignee ~= "" then
			table.insert(args, "--assignee")
			table.insert(args, tostring(input.assignee))
		end
		if input.project and input.project ~= "" then
			table.insert(args, "--project")
			table.insert(args, tostring(input.project))
		end
		if input.status and input.status ~= "" then
			table.insert(args, "--status")
			table.insert(args, tostring(input.status))
		end
		return run_bridge(args)
	end,
}

zeron.tool {
	name = "multica_comment_issue",
	run = function(input)
		local args = {
			"comment",
			tostring(input.identifier),
			"--body",
			tostring(input.body),
			"--voice",
		}
		if input.steer_active then
			table.insert(args, "--steer-active")
		end
		if input.status and input.status ~= "" then
			table.insert(args, "--status")
			table.insert(args, tostring(input.status))
		end
		return run_bridge(args)
	end,
}

zeron.tool {
	name = "multica_list_autopilots",
	run = function(input)
		local args = { "autopilots", "--voice" }
		if input and input.workspace and input.workspace ~= "" then
			table.insert(args, "--workspace")
			table.insert(args, tostring(input.workspace))
		end
		return run_bridge(args)
	end,
}
