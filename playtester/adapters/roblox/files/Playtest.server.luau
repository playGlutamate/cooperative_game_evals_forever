-- What an agent can do in your game, and what it is told. Change this file as you like: `playtester init` never touches it again.
-- It runs in Roblox Studio only, while `playtester` waits. In a live game it does nothing.
local Playtester = require(script.Parent.Playtester)

Playtester.start(function(play)
	play.about = "TODO: the goal of your game and what a player can do, in two or three sentences."

	-- walk_to, jump and wait. Take this out if your game has no character that walks.
	play:walking()

	-- Without `text`, an agent reads where it stands, its health, the leaderstats, and what is near.
	-- play.text = function(player)
	-- 	return `You have {player.leaderstats.Coins.Value} coins. The shop is at x 40, z 12.`
	-- end

	-- play.status = function(player)
	-- 	return if player.leaderstats.Coins.Value >= 100 then "won" else "playing"
	-- end

	-- play:action("buy", "Buy a thing from the shop", {
	-- 	thing = Playtester.choice("What to buy", { "sword", "boots" }),
	-- }, function(said, player)
	-- 	if player.leaderstats.Coins.Value < 10 then
	-- 		return false, "You need 10 coins."
	-- 	end
	-- 	Shop.buy(player, said.thing)
	-- 	return true
	-- end)

	-- play.reset = function(seed) Round.restart() end    -- without it, a person presses Stop and Play again
	-- play.players = 2                                   -- for Studio's local server with two players
end)
