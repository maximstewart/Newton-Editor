# Python imports
from unittest import mock

# Lib imports

# Application imports
from ..harness.requirements import RIPGREP
from .case import SymbolsCase



ACTOR: str  = '''class_name Actor extends Node2D
# var nope = 1
signal died(reason: String, by: Actor)
enum State { IDLE, RUN }
enum {
    LEFT, # one
    RIGHT = 4
}
const SPEED := 3.5
@export var health: int = 10
@export_range(0, 1) var armor = 1
@onready var label: Label = $Label
static func create(
    parent: Node,
    size := 1
) -> Actor:
    var inside = 1
    return null
func _ready(): pass
func hurt(amount: int) -> void:
    health -= amount
'''
PLAYER: str = '''extends Actor

var weapon: Weapon
var friend := Actor.new()
var timer: Timer

class Weapon:
    var owner: Actor
    func fire():
        INNER
    func stop(): pass

func _process(delta: float) -> void:
    var target: Actor = null
    var made = Weapon.new()
    if target:
        CODE

func last(enemy: Actor): pass
'''
FILES: dict[str, str] = {
    "project.godot":     "",
    "actors/actor.gd":   ACTOR,
    "actors/player.gd":  PLAYER,
    "actors/enemy.gd":   'extends "res://actors/player.gd"\nfunc bite():\n\tself.^\n'
}
ACTOR_NAMES: list[str]  = [
    "armor", "create", "died", "health", "hurt", "label", "LEFT", "RIGHT", "SPEED", "State", "_ready"
]
PLAYER_NAMES: list[str] = ["friend", "last", "timer", "Weapon", "weapon", "_process"]



class Godot(SymbolsCase):
    """ It has a reader of its own, so tree_sitter isn't needed. """

    plugins  = ["symbols_completer"]
    requires = [RIPGREP]

    def setUp(self):
        super(Godot, self).setUp()
        self.open_project(FILES, "actors/player.gd")
        self.assertEqual(self.app.file.ftype, "gdscript")

    def assert_code(self, code: str, *names: str):
        self.assert_at( PLAYER.replace("CODE", f"{code}^").replace("INNER", "pass"), *names )


    def test_own_class_then_bases(self):
        self.assertEqual( sorted( self.get_members("self.") ), sorted([*PLAYER_NAMES, *ACTOR_NAMES]) )
        self.assertEqual( set( self.get_members("self.")[:6] ), set(PLAYER_NAMES) )
        labels = { entry["text"]: entry["label"] for entry in self.get_entries() }
        self.assertEqual( labels["died"], "died(reason: String, by: Actor)" )
        self.assertEqual( labels["create"], "create(parent: Node, size := 1)" )
        self.assert_code("super.", *ACTOR_NAMES)

    def get_members(self, code: str) -> list[str]:
        self.set_marked( PLAYER.replace("CODE", f"{code}^").replace("INNER", "pass") )
        return self.get_names()

    def test_types(self):
        weapon = ["fire", "owner", "stop"]
        for code, names in [
            ( "target.",          ACTOR_NAMES ),
            ( "friend.",          ACTOR_NAMES ),
            ( "Actor.",           ACTOR_NAMES ),
            ( "Actor.create().",  ACTOR_NAMES ),
            ( "Actor.new().",     ACTOR_NAMES ),
            ( "weapon.owner.",    ACTOR_NAMES ),
            ( "weapon.",          weapon ),
            ( "made.",            weapon ),
            ( "timer.",           [] ),
            ( "enemy.",           [] ),
            ( "delta.",           [] )
        ]:
            with self.subTest(code): self.assert_code(code, *names)

    def test_inner_class(self):
        self.assert_at( PLAYER.replace("INNER", "self.^"), "fire", "owner", "stop" )

    def test_names(self):
        self.assert_code("he", "health")
        self.assert_code("We", "weapon", "Weapon")
        self.assert_code("Ac", "Actor")
        self.assert_code("pass")

    def test_based_on_a_path(self):
        self.open_marked( self.folder / "actors/enemy.gd", FILES["actors/enemy.gd"] )
        self.assertEqual( self.get_names()[0], "bite" )
        self.assertEqual( set( self.get_names()[1:] ), {*PLAYER_NAMES, *ACTOR_NAMES} )



class Missing(SymbolsCase):
    plugins  = ["symbols_completer"]
    requires = [RIPGREP]

    def test_without_tree_sitter(self):
        with mock.patch.dict( "sys.modules", { "tree_sitter": None } ), \
            self.assertLogs(logger, "WARNING") as logs:
            self.open_project({ "a.py": "class A:\n    a = 1\nA.^\n", "b.py": "" }, "a.py")
            self.assert_names()

        self.assertEqual( len(logs.output), 1 )
        self.assertIn( "tree_sitter plugin isn't loaded", logs.output[0] )

    def test_without_ripgrep(self):
        with mock.patch("subprocess.run", side_effect = FileNotFoundError), \
            self.assertLogs(logger, "WARNING") as logs:
            self.open_project({ "a.gd": "var a = 1\nfunc f():\n\tself.^\n" }, "a.gd")
            # Note: What's in the open file is still known.
            self.assert_names("a", "f")

        self.assertIn( "ripgrep (rg) isn't installed", logs.output[0] )
