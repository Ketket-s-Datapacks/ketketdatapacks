# The block-use advancement can also fire when vanilla has placed no frame.
execute store result score #frames dc.frame_place if entity @e[tag=dc.frame_pending,distance=..7]
execute if score #frames dc.frame_place matches 2.. run return run function ketket_dc:place/quarantine
execute unless score #frames dc.frame_place matches 1 run return 0
execute as @e[tag=dc.frame_pending,distance=..7,limit=1] if data entity @s Item run return run function ketket_dc:place/quarantine
execute as @e[tag=dc.frame_pending,distance=..7,limit=1] store result score #placed dc.frame_place run function ketket_dc:place/process_frame
kill @e[tag=dc.frame_pending,distance=..7,limit=1]
execute if score #placed dc.frame_place matches 0 unless entity @s[gamemode=creative] run function ketket_dc:place/refund
data remove storage ketket_dc:frame_placement x
data remove storage ketket_dc:frame_placement y
data remove storage ketket_dc:frame_placement z
