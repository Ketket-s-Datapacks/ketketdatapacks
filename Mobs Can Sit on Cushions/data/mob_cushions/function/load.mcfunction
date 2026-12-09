tellraw @a ["","[",{"text":"Mobs Can Sit on Cushions v1.0.1","color":"gold"},"] ",{"text":"Datapack has been reloaded. Check if there is a new version available. ","color":"green"},{"text":"Modrinth","underlined":true,"color":"white","click_event":{"action":"open_url","url":"https://modrinth.com/project/mobs-on-cushions"}}]
scoreboard objectives add mob_cushions.tick dummy
kill @e[type=minecraft:interaction,tag=mob_cushions.proxy]
schedule function mob_cushions:capture/tick 5t replace
