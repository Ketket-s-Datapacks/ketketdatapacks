advancement revoke @s only ketket_dc:place/legacy_glow_frame
tag @e[type=minecraft:glow_item_frame,tag=!dc.frame_unresolved,distance=..7,nbt={data:{ket.dc:1b}}] add dc.frame_pending
tag @e[type=minecraft:glow_item_frame,tag=!dc.frame_unresolved,distance=..7,nbt={data:{ket.dc:1}}] add dc.frame_pending
function ketket_dc:place/try_frame
