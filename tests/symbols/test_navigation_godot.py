# Python imports

# Lib imports

# Application imports
from ..harness.requirements import RIPGREP
from .navigation_case import NavigationCase



class Godot(NavigationCase):
    plugins  = ["symbols_completer"]
    requires = [RIPGREP]
    files    = {
        "player.gd":     '''extends Actor # @extends
signal hit # @hit
enum Kind { # @enum
    SMALL,
    BIG # @big
}
var speed := 1 # @speed
var target: Actor # @target
var text = "speed # no" # @text

func hurt(
    amount: int, # @amount
    by = Vector2(1, 2), from: Actor = null # @from
) -> void:
    speed -= amount # @use
    from.hurt(1) # @fromhurt
    self.hurt(2) # @selfhurt
    super.hurt(3) # @superhurt
    hurt(4) # @hurt
    for item in get_children(): # @loop
        item.hurt(5) # @item
    hit.emit() # @emit
    var kind = Kind.BIG # @kind
    # speed
''',
        "project.godot": "",
        "actor.gd":      '''class_name Actor # @actor
var health = 1 # @health
func hurt(amount): # @actorhurt
    health -= amount
''',
        "door.gd":       '''extends Node
class Lock: # @lock
    func hurt(): pass # @lockhurt
func open(lock: Lock):
    lock.hurt() # @uselock
'''
    }

    def find_line(self, mark: str) -> tuple:
        if not mark == "playerhurt": return super().find_line(mark)
        return self.folder / "player.gd", 10, "func hurt("

    def test_definitions(self):
        for mark, name, *expected in [
            ("extends",   "Actor",  "actor"),
            ("use",       "speed",  "speed"),
            ("use",       "amount", "amount"),
            ("fromhurt",  "from",   "from"),
            ("fromhurt",  "hurt",   "actorhurt"),
            ("superhurt", "hurt",   "actorhurt"),
            ("hurt",      "hurt",   "player.gd:11"),
            ("item",      "item",   "loop"),
            ("item",      "hurt",   "player.gd:11", "actorhurt", "lockhurt"),
            ("emit",      "hit",    "hit"),
            ("kind",      "Kind",   "enum"),
            ("uselock",   "hurt",   "lockhurt"),
            ("loop",      "get_children")
        ]:
            with self.subTest( (mark, name) ): self.assert_definition(mark, name, *expected)

    def test_implementations(self):
        self.assert_implementations("actor", "Actor", "extends")
        self.assert_implementations("actorhurt", "hurt", "player.gd:11")

    def test_references(self):
        self.assert_references(
            "playerhurt", "hurt", "player.gd:11", "actorhurt", "fromhurt", "selfhurt", "superhurt",
            "hurt", "item?"
        )
        self.assert_references("lockhurt", "hurt", "lockhurt", "uselock", "item?")
        self.assert_references("speed", "speed", "speed", "use")
        self.assert_references("amount", "amount", "amount", "use")
        self.assert_references("actor", "Actor", "actor", "extends", "target", "from")
