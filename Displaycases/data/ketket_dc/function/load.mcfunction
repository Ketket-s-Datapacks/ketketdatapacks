tellraw @a ["","[",{"text":"Display Cases v0.9","color":"gold"},"] ",{"text":"Datapack has been reloaded. Check if there is a new version available. ","color":"green"},{"text":"Modrinth","underlined":true,"color":"white",click_event:{"action":"open_url","url":"https://modrinth.com/datapack/ketkets-displaycases"}}]


scoreboard objectives add dc.shift custom:sneak_time
scoreboard players add @a dc.shift 0

scoreboard objectives add dc.frame_place dummy

scoreboard objectives add dc.convert trigger
