"""WCF parser tests — fixture HTML only, never hits the network."""

from croquet_cards import wcf


# A trimmed-down copy of the shape WCF's player_full.php returns.
FIXTURE = """
<html><body>
<b>Full listing for Jordan Avery (USA)</b>
<input type="hidden" name="playcode" value=12345>
<table>
<tr><td><b><a href="player.php?year=2024&p=12345">2024</a></b></td>
    <td>40</td><td>27</td><td>67</td><td>2100</td><td>2080</td><td>2090</td><td>18</td></tr>
<tr><td><b><a href="player.php?year=2025&p=12345">2025</a></b></td>
    <td>40</td><td>29</td><td>72</td><td>2125</td><td>2110</td><td>2118</td><td>20</td></tr>
<tr><td><b>Total</b></td><td>80</td><td>56</td><td>70</td></tr>
</table>
Max DG in last 12 months: <b>2150</b>
</body></html>
"""


def test_parse_full_record():
    rec = wcf.parse_player_record(FIXTURE, source_url="http://example/test")
    assert rec is not None
    assert rec["name"] == "Jordan Avery"
    assert rec["country"] == "USA"
    assert rec["playcode"] == "12345"
    assert len(rec["years"]) == 2
    assert rec["current_dgrade"] == 2125          # most recent year
    assert rec["max_dg_12m"] == 2150
    assert rec["total_games"] == 80
    assert rec["total_wins"] == 56
    assert rec["total_percent"] == 70
    assert rec["source_url"] == "http://example/test"


def test_years_sorted_ascending():
    rec = wcf.parse_player_record(FIXTURE)
    assert [y["year"] for y in rec["years"]] == [2024, 2025]


def test_garbage_returns_none():
    assert wcf.parse_player_record("<html>not a player page</html>") is None


def test_display_grade_prefers_peak():
    rec = {"max_dg_12m": 2150, "current_dgrade": 2125,
           "years": [{"year": 2025, "dgrade": 2125}]}
    assert wcf.display_grade(rec) == 2150


def test_display_grade_falls_back_to_recent_year():
    rec = {"max_dg_12m": None, "current_dgrade": None,
           "years": [{"year": 2025, "dgrade": 2125}]}
    assert wcf.display_grade(rec) == 2125


def test_display_grade_none_safe():
    assert wcf.display_grade(None) is None
    assert wcf.display_grade({}) is None


def test_split_name():
    assert wcf.split_name("Jordan Avery") == ("Jordan", "Avery")
    assert wcf.split_name("John van der Berg") == ("John", "van der Berg")
    assert wcf.split_name("Cher") == ("Cher", "")
