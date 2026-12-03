# Retain the support and direction of wall-mounted cases when changing the item.
$execute if block ~ ~ ~ minecraft:oak_button[face=wall,facing=north] run return run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=north,powered=$(powered)]
$execute if block ~ ~ ~ minecraft:oak_button[face=wall,facing=south] run return run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=south,powered=$(powered)]
$execute if block ~ ~ ~ minecraft:oak_button[face=wall,facing=west] run return run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=west,powered=$(powered)]
$execute if block ~ ~ ~ minecraft:oak_button[face=wall,facing=east] run return run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=east,powered=$(powered)]

execute unless block ~ ~ ~ minecraft:oak_button[face=floor] run return 0
$setblock ~ ~ ~ $(pulse)
$setblock ~ ~ ~ minecraft:oak_button[face=floor,powered=$(powered)]
