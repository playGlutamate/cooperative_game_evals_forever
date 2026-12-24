--!nonstrict
-- Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
--
-- Lets an agent play this place while you test it in Roblox Studio. In a live game it does nothing: Roblox blocks the connection
-- outside Studio, and `start` returns before it tries. What your game offers stands in Playtest.server.luau beside this file.

local HttpService = game:GetService("HttpService")
local LogService = game:GetService("LogService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local MOST_PROBLEMS = 50
local PLAYERS_SECONDS = 60
local BUSY_SECONDS = 10

type Schema = { [string]: any }
type Said = { [string]: any }
type Status = "playing" | "won" | "lost" | "over"
-- An action that cannot be done returns false and a sentence for the player: return false, "There is a wall."
type Act = (said: Said, player: Player) -> (boolean?, string?)
type Action = {
	name: string,
	description: string,
	arguments: { [string]: Schema },
	act: Act,
	lasts: number,
	isDone: ((player: Player) -> boolean)?,
}

local Playtester = {}
local Play = {}
Play.__index = Play

-- What an action must be told ---------------------------------------------------------------------------------------------

local function schema(kind: string, description: string?, more: Schema?): Schema
	local made: Schema = more or {}
	made.type = kind
	made.description = description
	return made
end

function Playtester.choice(description: string, choices: { string }): Schema
	return schema("string", description, { enum = choices })
end

function Playtester.text(description: string?): Schema
	return schema("string", description)
end

function Playtester.number(description: string?, least: number?, most: number?): Schema
	return schema("number", description, { minimum = least, maximum = most })
end

function Playtester.whole(description: string?, least: number?, most: number?): Schema
	return schema("integer", description, { minimum = least, maximum = most })
end

function Playtester.flag(description: string?): Schema
	return schema("boolean", description)
end

-- The player may leave this one out.
function Playtester.optional(of: Schema): Schema
	local made = table.clone(of)
	made.optional = true
	return made
end

local KINDS = { string = "string", number = "number", integer = "number", boolean = "boolean" }

-- What is wrong with a value, in a sentence for the player. nil if nothing is.
local function wrong(name: string, value: any, wanted: Schema): string?
	if typeof(value) ~= KINDS[wanted.type] then
		return `{name} must be a {if wanted.type == "string" then "text" else wanted.type}.`
	end
	if wanted.enum and not table.find(wanted.enum, value) then
		return `{name} must be one of: {table.concat(wanted.enum, ", ")}.`
	end
	if wanted.type == "integer" and value % 1 ~= 0 then
		return `{name} must be a whole number.`
	end
	if wanted.minimum and value < wanted.minimum then
		return `{name} must be at least {wanted.minimum}.`
	end
	if wanted.maximum and value > wanted.maximum then
		return `{name} must be at most {wanted.maximum}.`
	end
	return nil
end

-- What the maker says about the game ------------------------------------------------------------------------------------------

local function newPlay()
	return setmetatable({
		-- What an agent reads first: the goal and the controls.
		about = nil :: string?,
		name = nil :: string?,
		-- How many agents play. For more than one, start a local server with as many players in Studio's Test tab.
		players = 1,
		-- What this player can know now, in words. Never a secret: the agent reads it.
		text = nil :: ((player: Player) -> string)?,
		status = nil :: ((player: Player) -> Status)?,
		-- Anything that you want to see in the report. The agent does not see it.
		state = nil :: (() -> { [string]: any })?,
		-- Which actions work now, by name. Without it, all of them.
		available = nil :: ((player: Player) -> { string })?,
		-- Whose turn it is, in a game with turns.
		turn = nil :: (() -> { Player })?,
		-- How to start again. The seed may be nil.
		reset = nil :: ((seed: number?) -> ())?,

		_actions = {} :: { Action },
		_seats = {} :: { Player },
		_events = {} :: { [string]: { string } },
		_problems = {} :: { string },
		_sent = {} :: { [string]: string },
		_since = os.clock(),
	}, Play)
end

export type Play = typeof(newPlay())

-- Names something that a player can do. `arguments` may be {}. Afterwards the game runs on for a quarter of a second; `lasts`
-- changes that, and `isDone` waits until something is over, but not longer than `lasts` (10 seconds if left out).
function Play.action(
	self: Play,
	name: string,
	description: string,
	arguments: { [string]: Schema },
	act: Act,
	how: { lasts: number?, isDone: ((player: Player) -> boolean)? }?
)
	assert(#name <= 64 and string.match(name, "^[%w_-]+$"), `An action's name has 1 to 64 letters, digits, _ or -: "{name}"`)
	for _, other in self._actions do
		assert(other.name ~= name, `There are two actions with the name "{name}"`)
	end
	local isDone = if how then how.isDone else nil
	local lasts = if how and how.lasts then how.lasts elseif isDone then 10 else 0.25
	table.insert(self._actions, {
		name = name,
		description = description,
		arguments = arguments,
		act = act,
		lasts = lasts,
		isDone = isDone,
	})
end

-- Tells one player, or all of them, what just happened, in one short sentence.
function Play.event(self: Play, sentence: string, player: Player?)
	for seat, one in self._seats do
		if player == nil or player == one then
			table.insert(self._events[`player{seat}`], sentence)
		end
	end
end

local function humanoidOf(player: Player): Humanoid?
	local character = player.Character
	return if character then character:FindFirstChildOfClass("Humanoid") else nil
end

local function placeOf(player: Player): Vector3?
	local character = player.Character
	return if character then character:GetPivot().Position else nil
end

-- Actions that fit most games with a character: walk_to, jump and wait.
function Play.walking(self: Play)
	self:action("walk_to", "Walk to a place on the ground. It may be blocked on the way: compare where you stand afterwards.", {
		x = Playtester.number("As in the text"),
		z = Playtester.number("As in the text"),
	}, function(said, player)
		local humanoid, from = humanoidOf(player), placeOf(player)
		if not humanoid or not from or humanoid.Health <= 0 then
			return false, "You have no body now. Wait a moment."
		end
		humanoid:MoveTo(Vector3.new(said.x, from.Y, said.z))
		return true
	end, {
		lasts = 8, -- Roblox itself gives up after 8 seconds
		isDone = function(player)
			local humanoid = humanoidOf(player)
			return not humanoid or humanoid.MoveDirection.Magnitude < 0.01
		end,
	})
	self:action("jump", "Jump once.", {}, function(_, player)
		local humanoid = humanoidOf(player)
		if not humanoid or humanoid.Health <= 0 then
			return false, "You have no body now. Wait a moment."
		end
		humanoid.Jump = true
		return true
	end, { lasts = 1 })
	self:action("wait", "Let time pass.", { seconds = Playtester.number(nil, 0.1, 10) }, function(said)
		task.wait(said.seconds)
		return true
	end, { lasts = 0 })
end

local function rounded(number: number): number
	return math.round(number * 10) / 10
end

-- What every place can say without its maker: where the player stands, health, the scores that Roblox shows, and what is near.
local function usualText(player: Player): string
	local humanoid, at = humanoidOf(player), placeOf(player)
	if not humanoid or not at then
		return "You have no body now."
	end
	local lines = {
		`You stand at x {rounded(at.X)}, y {rounded(at.Y)}, z {rounded(at.Z)}. y is up. Health {math.ceil(humanoid.Health)} of {math.ceil(humanoid.MaxHealth)}.`,
	}
	local scores = player:FindFirstChild("leaderstats")
	for _, score in if scores then scores:GetChildren() else {} do
		if score:IsA("ValueBase") then
			table.insert(lines, `{score.Name}: {(score :: any).Value}`)
		end
	end
	local near: { { far: number, line: string } } = {}
	for _, thing in Workspace:GetChildren() do
		if thing:IsA("PVInstance") and thing ~= player.Character and not thing:IsA("Terrain") and thing.Name ~= "Baseplate" then
			local place = thing:GetPivot().Position
			local far = (place - at).Magnitude
			if far < 100 then
				table.insert(near, { far = far, line = `{thing.Name} at x {rounded(place.X)}, y {rounded(place.Y)}, z {rounded(place.Z)}` })
			end
		end
	end
	table.sort(near, function(a, b)
		return a.far < b.far
	end)
	for index = 1, math.min(#near, 12) do
		table.insert(lines, `Near: {near[index].line}`)
	end
	return table.concat(lines, "\n")
end

-- The protocol ----------------------------------------------------------------------------------------------------------------

function Play._problem(self: Play, problem: string)
	if #self._problems < MOST_PROBLEMS and not table.find(self._problems, problem) then
		table.insert(self._problems, problem)
	end
end

-- The game's own functions may fail. The report says so, and the playtest goes on.
function Play._ask(self: Play, question: any, ...: any): any
	if question == nil then
		return nil
	end
	local fine, answer = xpcall(question, function(problem)
		return `{tostring(problem)}\n{debug.traceback()}`
	end, ...)
	if fine then
		return answer
	end
	self:_problem(answer)
	return nil
end

function Play._statusOf(self: Play, player: Player): Status
	return self:_ask(self.status, player) or "playing"
end

function Play._seatsOf(self: Play, players: { Player }?): { string }?
	if players == nil then
		return nil
	end
	local names = {}
	for seat, player in self._seats do
		if table.find(players, player) then
			table.insert(names, `player{seat}`)
		end
	end
	return names
end

function Play._describe(self: Play): { any }
	local list = {}
	for _, action in self._actions do
		local one: { [string]: any } = { name = action.name, description = action.description }
		-- An empty table would become a list in JSON, so an action without arguments leaves them out.
		if next(action.arguments) ~= nil then
			local properties, required = {}, {}
			for name, wanted in action.arguments do
				local clean = table.clone(wanted)
				clean.optional = nil
				properties[name] = clean
				if not wanted.optional then
					table.insert(required, name)
				end
			end
			table.sort(required)
			one.arguments = {
				type = "object",
				properties = properties,
				required = if #required > 0 then required else nil,
			}
		end
		table.insert(list, one)
	end
	return list
end

function Play._hello(self: Play): { [string]: any }
	local can = {}
	if self.reset then
		table.insert(can, "reset")
		table.insert(can, "seed")
	end
	if self.state then
		table.insert(can, "state")
	end
	local hello: { [string]: any } = {
		op = "hello",
		protocol = "playtester/1",
		game = self.name or game.Name,
		engine = "roblox",
		about = self.about,
		actions = self:_describe(),
		-- The game goes on while an agent thinks. Roblox gives scripts no way to stop it.
		real_time = true,
	}
	if self.players > 1 then
		-- Not the names of the accounts: those are nobody's business.
		hello.players = self:_seatsOf(self._seats)
		if not self.turn then
			table.insert(can, "together")
		end
	end
	-- Whether an empty table is a list or an object in JSON is not ours to say, so empty lists are left out.
	hello.can = if #can > 0 then can else nil
	return hello
end

function Play._observe(self: Play, seat: string, player: Player): { [string]: any }
	local seen: { [string]: any } = {
		ok = true,
		status = self:_statusOf(player),
		time = math.round((os.clock() - self._since) * 1000) / 1000,
		text = self:_ask(self.text or usualText, player),
		turn = self:_seatsOf(self:_ask(self.turn)),
	}
	if #self._events[seat] > 0 then
		seen.events = self._events[seat]
		self._events[seat] = {}
	end
	local state = self:_ask(self.state)
	if typeof(state) == "table" and next(state) ~= nil then
		seen.state = state
	end
	local now = self:_ask(self.available, player)
	if now then
		local names = table.concat(now, ",")
		if self._sent[seat] ~= names then
			self._sent[seat] = names
			seen.actions = now
		end
	end
	return seen
end

function Play._player(self: Play, name: any): (string?, Player?)
	if self.players <= 1 then
		return "player1", self._seats[1]
	end
	for seat, player in self._seats do
		if name == `player{seat}` then
			return name, player
		end
	end
	return nil, nil
end

-- Checks an action and does it, until its effect can be seen. Returns why not, if it cannot be done.
function Play._act(self: Play, player: Player, name: any, said: any): string?
	local action: Action? = nil
	for _, one in self._actions do
		if one.name == name then
			action = one
		end
	end
	if not action then
		return `There is no action {HttpService:JSONEncode(name or "")}.`
	end
	if player.Parent == nil then
		return "You have left the game."
	end
	if self:_statusOf(player) ~= "playing" then
		return "The game has ended."
	end
	local turn = self:_ask(self.turn)
	if turn and not table.find(turn, player) then
		return "It is not your turn."
	end
	local now = self:_ask(self.available, player)
	if now and not table.find(now, action.name) then
		return `{action.name} does not work now.`
	end
	local given = if typeof(said) == "table" then said else {}
	for argument, wanted in action.arguments do
		if given[argument] == nil then
			if not wanted.optional then
				return `{action.name} needs {argument}.`
			end
		else
			local problem = wrong(argument, given[argument], wanted)
			if problem then
				return problem
			end
		end
	end
	local why: string? = nil
	local failed = true
	self:_ask(function()
		local done, reason = action.act(given, player)
		failed = false
		if done == false then
			why = reason or "That cannot be done now."
		end
	end)
	if failed then
		return "Something went wrong in the game."
	end
	if why then
		return why
	end
	if action.isDone then
		local from = os.clock()
		task.wait(0.25) -- so that a movement has begun
		while os.clock() - from < action.lasts and not self:_ask(action.isDone, player) do
			task.wait()
		end
	elseif action.lasts > 0 then
		task.wait(action.lasts)
	end
	return nil
end

function Play._together(self: Play, all: any): { [string]: any }
	if typeof(all) ~= "table" or next(all) == nil or self.players <= 1 or self.turn then
		return { ok = false, error = "This game has no such actions together." }
	end
	for name in all do
		if not self:_player(name) then
			return { ok = false, error = `There is no player {name}.` }
		end
	end
	local refusals: { [string]: string } = {}
	local open = 0
	for name, one in all do
		open += 1
		-- Everybody begins in the same moment, and time passes once.
		task.spawn(function()
			local _, player = self:_player(name)
			local move = if typeof(one) == "table" then one else {}
			local why = self:_act(player :: Player, move.name, move.arguments)
			if why then
				refusals[name] = why
			end
			open -= 1
		end)
	end
	while open > 0 do
		task.wait()
	end
	local players = {}
	for name in all do
		local _, player = self:_player(name)
		players[name] = if refusals[name]
			then { ok = false, error = refusals[name] } :: any
			else self:_observe(name, player :: Player)
	end
	return { ok = true, players = players }
end

function Play._answer(self: Play, asked: { [string]: any }): { [string]: any }
	local op = asked.op
	if op == "quit" then
		return { ok = true }
	end
	if op == "act" and asked.together ~= nil then
		return self:_together(asked.together)
	end
	if op == "reset" then
		local reset = self.reset
		if not reset then
			return { ok = false, error = "This game cannot start again by itself." }
		end
		local problems = #self._problems
		for seat in self._seats do
			self._events[`player{seat}`] = {}
		end
		self:_ask(reset, asked.seed)
		if #self._problems > problems then
			return { ok = false, error = "Something went wrong in the game." }
		end
		table.clear(self._sent)
		self._since = os.clock()
		task.wait(0.25)
		return self:_observe("player1", self._seats[1])
	end
	if op ~= "act" and op ~= "observe" then
		return { ok = false, error = `There is no op {HttpService:JSONEncode(op or "")}.` }
	end
	local seat, player = self:_player(asked.player)
	if not seat or not player then
		return { ok = false, error = `There is no player {HttpService:JSONEncode(asked.player or "")}.` }
	end
	if op == "act" then
		local why = self:_act(player, asked.name, asked.arguments)
		if why then
			return { ok = false, error = why }
		end
	end
	return self:_observe(seat, player)
end

local function endTest(why: string)
	print(`playtester: {why}`)
	-- Roblox ends a test for a script only in some ways of testing.
	local ended = pcall(function()
		(game:GetService("StudioTestService" :: any) :: any):EndTest(why)
	end)
	if not ended then
		print("playtester: you can press Stop now.")
	end
end

function Play._connect(self: Play, address: string, token: string)
	local made, client = pcall(function()
		return (HttpService :: any):CreateWebStreamClient((Enum :: any).WebStreamClientType.WebSocket, { Url = `ws://{address}/{token}` })
	end)
	if not made then
		warn(`playtester: cannot connect: {client}. Is Allow HTTP Requests on, in Experience Settings, Security?`)
		return
	end
	local over = false

	local function send(message: { [string]: any })
		local fine, text = pcall(HttpService.JSONEncode, HttpService, message)
		if not fine then
			-- Only the maker's state can hold what JSON cannot.
			self:_problem(`The state cannot be written as JSON: {text}`)
			message.state = nil
			for _, one in message.players or {} do
				if typeof(one) == "table" then
					one.state = nil
				end
			end
			text = HttpService:JSONEncode(message)
		end
		client:Send(text)
	end

	local function finish(why: string)
		if not over then
			over = true
			endTest(why)
		end
	end

	client.Opened:Connect(function()
		send(self:_hello())
	end)
	client.Closed:Connect(function()
		finish("the tester is gone.")
	end)
	client.Error:Connect(function(_, problem)
		warn(`playtester: {problem}`)
	end)
	client.MessageReceived:Connect(function(text)
		local fine, asked = pcall(HttpService.JSONDecode, HttpService, text)
		if not fine or typeof(asked) ~= "table" then
			send({ ok = false, error = "This is not a request." })
			return
		end
		if asked.op == "refused" then
			warn(`playtester: the tester does not accept this game: {asked.error}`)
			return
		end
		local answered = false
		task.delay(BUSY_SECONDS, function()
			while not answered and not over do
				send({ id = asked.id, busy = true })
				task.wait(BUSY_SECONDS)
			end
		end)
		local known, answer = pcall(self._answer, self, asked)
		if not known then
			self:_problem(tostring(answer))
			answer = { ok = false, error = "Something went wrong in the game." }
		end
		answered = true
		answer.id = asked.id
		if #self._problems > 0 then
			answer.problems = self._problems
			self._problems = {}
		end
		send(answer)
		if asked.op == "quit" then
			finish("the playtest is done.")
			client:Close()
		end
	end)
end

-- Where the tester waits. While it does, Rojo syncs a module named PlaytesterConnect into Studio. Without Rojo, playtester prints
-- a line for Studio's command bar, which sets the two attributes.
local function whereTo(): (string?, string?)
	local found = script.Parent:FindFirstChild("PlaytesterConnect")
	if found and found:IsA("ModuleScript") then
		local values = (require :: any)(found)
		return values.address, values.token
	end
	return script:GetAttribute("Address"), script:GetAttribute("Token")
end

-- Starts if a tester waits. The function names what your game offers; it is called once, before the players are there.
function Playtester.start(describe: (play: Play) -> ())
	if not RunService:IsStudio() or not RunService:IsServer() then
		return
	end
	local address, token = whereTo()
	if not address or address == "" then
		return
	end
	local play = newPlay()
	describe(play)

	LogService.MessageOut:Connect(function(message, kind)
		if kind == Enum.MessageType.MessageError then
			play:_problem(message)
		end
	end)

	task.spawn(function()
		local from = os.clock()
		while #Players:GetPlayers() < play.players do
			if os.clock() - from > PLAYERS_SECONDS then
				warn(
					`playtester: this playtest needs {play.players} players, and {#Players:GetPlayers()} are here. In Studio's Test tab, `
						.. "choose the number of players and start a local server."
				)
				return
			end
			task.wait(0.1)
		end
		for seat = 1, play.players do
			local player = Players:GetPlayers()[seat]
			play._seats[seat] = player
			play._events[`player{seat}`] = {}
			while not player.Character and os.clock() - from < PLAYERS_SECONDS do
				task.wait(0.1)
			end
		end
		play._since = os.clock()
		play:_connect(address :: string, token or "")
	end)
end

return Playtester
