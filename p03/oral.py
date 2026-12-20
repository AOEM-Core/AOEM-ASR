"""Stable IDs used by Cycles and Vulkan. ID 1 is the skin."""
def group(name):
    for word,code in [('乳牙',2),('舌.',3),('牙龈',4),('口腔内壁',5),('内唇回转',7)]:
        if word in name:return code
    return 6
