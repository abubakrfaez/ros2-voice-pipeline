"""Checks of the window, run without showing it: python3 -m pytest h5_house_sim/test"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from h5_house_sim.house_map import HouseMap  # noqa: E402
from h5_house_sim.house_view import LONGEST_COMMAND, HouseView  # noqa: E402

WORLD = os.path.join(HERE, '..', '..', 'h0_house_world', 'worlds', 'house_world.sdf')
PLACES = {'kitchen': (1.20, -0.75), 'bathroom': (-3.50, 2.60)}


def make_view(sent):
    return HouseView(HouseMap.from_world_file(WORLD), PLACES, on_command=sent.append, window=False)


def test_typing_a_command():
    sent = []
    view = make_view(sent)
    for key in list('go to kitchem') + ['backspace', 'n']:
        view.key(key)
    assert sent == [] and view.entry.get_text() == '> go to kitchen_'
    view.key('enter')
    assert sent == ['go to kitchen'] and view.entry.get_text() == '> _'
    view.key('enter')                         # an empty line sends nothing
    for key in ['shift', 'ctrl+c', None]:     # keys that are not letters change nothing
        view.key(key)
    assert sent == ['go to kitchen'] and view.typed == ''
    for key in list('xyz') + ['escape']:      # Escape clears the line
        view.key(key)
    assert view.typed == ''
    view.key('up')                            # the up key brings the last command back
    view.key('enter')
    assert sent == ['go to kitchen', 'go to kitchen']
    for key in 'x' * (LONGEST_COMMAND + 20):
        view.key(key)
    assert len(view.typed) == LONGEST_COMMAND
    assert view.open
    view.close()
    assert not view.open


def test_picture_is_saved(tmp_path):
    view = make_view([])
    view.update((0.0, 0.0, 1.57), path=[(0.0, 0.0), (-3.5, 2.6)], trail=[(0.5, 0.0), (0.0, 0.0)],
                status='Going to bathroom, 4.4 m left', messages=[('typed', 'go to bathroom')])
    target = tmp_path / 'house.png'
    view.save(str(target))
    assert target.stat().st_size > 10000
    assert [p.name for p in tmp_path.iterdir()] == ['house.png']
    view.close()
