-- A stand-in for Roblox Studio, for the runtime Lune: `lune run stand_in.luau <folder of the adapter> <place> <address> <token>`.
-- Written by us from what we know of Roblox's classes. It holds only the members that Playtester.luau uses. It finds mistakes in
-- our code; it cannot find a mistake in what we believe about Roblox.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local net = require("@lune/net")
local process = require("@lune/process")
local serde = require("@lune/serde")
local task = require("@lune/task")

local folder, place, address, token = table.unpack(process.args)

local function signal()
	local handlers = {}
	return {
		Connect = function(_, handler)
			table.insert(handlers, handler)
			return {}
		end,
		Fire = function(_, ...)
			for _, handler in handlers do
				task.spawn(handler, ...)
			end
		end,
	}
end

local Vector = {}
Vector.__index = function(self, key)
	return if key == "Magnitude" then math.sqrt(self.X ^ 2 + self.Y ^ 2 + self.Z ^ 2) else nil
end
local function vector(x: number, y: number, z: number)
	return setmetatable({ X = x, Y = y, Z = z }, Vector) :: any
end
Vector.__sub = function(a, b)
	return vector(a.X - b.X, a.Y - b.Y, a.Z - b.Z)
end

local function instance(class: string, name: string, more: { [string]: any }?): any
	local made: any = more or {}
	made.Name = name
	made.class = class
	made.children = {}
	local parents = { Model = "PVInstance", Part = "PVInstance", IntValue = "ValueBase", Terrain = "PVInstance" }
	function made:IsA(wanted)
		return self.class == wanted or parents[self.class] == wanted
	end
	function made:GetChildren()
		return self.children
	end
	function made:FindFirstChild(wanted)
		for _, child in self.children do
			if child.Name == wanted then
				return child
			end
		end
		return nil
	end
	function made:FindFirstChildOfClass(wanted)
		for _, child in self.children do
			if child.class == wanted then
				return child
			end
		end
		return nil
	end
	function made:GetAttribute(wanted)
		return (self.attributes or {})[wanted]
	end
	function made:GetPivot()
		return { Position = self.at }
	end
	-- As in Roblox, a child can be reached by its name.
	return setmetatable(made, { __index = made.FindFirstChild })
end

local function add(parent, child)
	child.Parent = parent
	table.insert(parent.children, child)
	return child
end

local HTTP = instance("HttpService", "HttpService")
function HTTP:JSONEncode(value)
	return serde.encode("json", value)
end
function HTTP:JSONDecode(text)
	return serde.decode("json", text)
end
function HTTP:CreateWebStreamClient(kind, options)
	assert(kind == "WebSocket", "only a WebSocket works here")
	if place == "forbidden" then
		error("Http requests are not enabled. Enable via game settings")
	end
	local client = { Opened = signal(), Closed = signal(), Error = signal(), MessageReceived = signal() }
	local socket
	function client:Send(text)
		assert(typeof(text) == "string", "Send wants a text")
		socket:send(text)
	end
	function client:Close()
		socket:close()
	end
	task.defer(function()
		local fine, problem = pcall(function()
			socket = net.socket(options.Url)
		end)
		if not fine then
			client.Error:Fire(0, tostring(problem))
			client.Closed:Fire()
			return
		end
		client.Opened:Fire(101, "")
		while true do
			local fine, message = pcall(socket.next, socket)
			if not fine or message == nil then
				break
			end
			client.MessageReceived:Fire(message)
		end
		client.Closed:Fire()
	end)
	return client
end

local errors = signal()
local Players = instance("Players", "Players")
function Players:GetPlayers()
	return table.clone(self.children)
end
local Workspace = instance("Workspace", "Workspace")
add(Workspace, instance("Terrain", "Terrain", { at = vector(0, 0, 0) }))
add(Workspace, instance("Part", "Baseplate", { at = vector(0, 0, 0) }))
local coin = add(Workspace, instance("Part", "Coin", { at = vector(10, 3, 5) }))
add(Workspace, instance("Model", "Far Castle", { at = vector(900, 3, 5) }))

local ended = false
local services: { [string]: any } = {
	HttpService = HTTP,
	LogService = { MessageOut = errors },
	Players = Players,
	RunService = {
		IsStudio = function()
			return place ~= "live"
		end,
		IsServer = function()
			return true
		end,
	},
	Workspace = Workspace,
	StudioTestService = {
		EndTest = function()
			if place == "stubborn" then
				error("EndTest works only in a test that a plugin has started")
			end
			ended = true
		end,
	},
}
local game = {
	Name = "Coins",
	GetService = function(_, name)
		return assert(services[name], `no service {name}`)
	end,
}

-- One player with a body that walks 16 studs in a second, and a score.
local function join(name: string, x: number)
	local player = add(Players, instance("Player", name))
	add(add(player, instance("Folder", "leaderstats")), instance("IntValue", "Coins", { Value = 0 }))
	task.delay(0.2, function()
		local body = instance("Model", name, { at = vector(x, 3, 0) })
		local humanoid = add(body, instance("Humanoid", "Humanoid", { Health = 99.5, MaxHealth = 100, jumps = 0 }))
		humanoid.MoveDirection = vector(0, 0, 0)
		function humanoid:MoveTo(goal)
			assert(goal.Y == body.at.Y)
			self.goal = goal
		end
		add(Workspace, body)
		player.Character = body
		while true do
			local seconds = task.wait(1 / 60)
			if humanoid.Jump then
				humanoid.Jump = false
				humanoid.jumps += 1
			end
			if humanoid.goal then
				local way = humanoid.goal - body.at
				local step = math.min(1, 16 * seconds / math.max(way.Magnitude, 0.001))
				body.at = vector(body.at.X + way.X * step, 3, body.at.Z + way.Z * step)
				humanoid.MoveDirection = vector(way.X / way.Magnitude, 0, way.Z / way.Magnitude)
				if step == 1 then
					humanoid.goal = nil
					humanoid.MoveDirection = vector(0, 0, 0)
				end
			end
			if coin.Parent and (coin.at - body.at).Magnitude < 2 then
				table.remove(Workspace.children, table.find(Workspace.children, coin))
				coin.Parent = nil
				player.leaderstats.Coins.Value += 1
			end
		end
	end)
end

-- Runs a script of the adapter as Roblox would: with these globals and nothing of Lune.
local parent = instance("Folder", "Playtester")
local environment: { [string]: any }
local function run(file: string, script: any)
	local own = table.clone(environment)
	own.script = script
	local fine, result = xpcall(function()
		return luau.load(fs.readFile(`{folder}/{file}`), { debugName = file, environment = own, injectGlobals = true })()
	end, function(problem)
		return `{problem}\n{debug.traceback()}`
	end)
	if not fine then
		print(result)
		process.exit(1)
	end
	return result
end
local module = add(parent, instance("ModuleScript", "Playtester"))
local loaded
environment = {
	game = game,
	task = task,
	Vector3 = { new = vector },
	Enum = { MessageType = { MessageError = "MessageError" }, WebStreamClientType = { WebSocket = "WebSocket" } },
	typeof = function(value)
		return if getmetatable(value) == Vector then "Vector3" else typeof(value)
	end,
	warn = function(...)
		print("WARN", ...)
	end,
	require = function(of)
		if of.values then
			return of.values
		end
		loaded = loaded or run("Playtester.luau", module)
		return loaded
	end,
}
if place == "attributes" then
	module.attributes = { Address = address, Token = token }
elseif address then
	add(parent, instance("ModuleScript", "PlaytesterConnect", { values = { address = address, token = token } }))
end

join("a_secret_account_name", 0)
if place == "two" or place == "turns" then
	task.delay(0.3, join, "another_account", 4)
end

if place == "template" then
	run("Playtest.server.luau", add(parent, instance("Script", "Playtest")))
else
	local Playtester = environment.require(module)
	Playtester.start(function(play)
		play.about = "Take the coin."
		play:walking()
		play.state = function()
			local first = Players:GetPlayers()[1]
			return { jumps = first.Character.children[1].jumps, broken = if place == "bad state" then print else nil }
		end
		play.reset = function(seed)
			play:event(`a new day {seed}`)
		end
		play:action("buy", "Buy", {
			thing = Playtester.choice("What", { "sword", "boots" }),
			many = Playtester.optional(Playtester.whole("How many", 1, 5)),
		}, function(said, player)
			if said.thing == "boots" then
				return false, "You need 10 coins."
			end
			play:event(`somebody bought {said.many or 1} {said.thing}`)
			return true
		end)
		play:action("break_it", "An error", {}, function()
			error("a broken wheel")
		end)
		play:action("shout", "An error elsewhere", {}, function()
			errors:Fire("Workspace.Door:12: attempt to index nil", "MessageError")
			errors:Fire("only a note", "MessageOutput")
		end, { lasts = 0.1 })
		if place == "coins" then
			play.status = function(player)
				return if player.leaderstats.Coins.Value > 0 then "won" else "playing"
			end
			play.available = function(player)
				return if player.Character.at.X > 5 then { "walk_to" } else { "walk_to", "jump", "wait", "buy", "break_it", "shout" }
			end
		elseif place == "two" or place == "turns" then
			play.players = 2
		end
		if place == "turns" then
			local next = 1
			play.turn = function()
				return { Players:GetPlayers()[next] }
			end
			play:action("pass", "Pass", {}, function()
				next = 3 - next
				return true
			end, { lasts = 0 })
		end
	end)
end

local from = os.clock()
while not ended and os.clock() - from < (if place == "live" or not address then 1 else 40) do
	task.wait(0.05)
	if place == "stubborn" and os.clock() - from > 4 then
		break
	end
end
print(if ended then "test ended" else "still there")
process.exit(0)
