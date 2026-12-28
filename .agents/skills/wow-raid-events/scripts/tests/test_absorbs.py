from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_route import read_key
from test_audit_route import START, END, HEADER, HIT

PREFIX = 'Player-a,"One, Two",0x511,0,Creature-a,Target,0xa48,0'
OWNER = 'Creature-b,Caster,0xa48,0'
SHIELD = '42,"Shield, Example",0x8'
AURA = OWNER + ',Creature-a,Target,0xa48,0,' + SHIELD + ',BUFF,'
APPLY = 'SPELL_AURA_APPLIED,' + AURA + '100'
REMOVE = 'SPELL_AURA_REMOVED,' + AURA + '30'
SWING = 'SPELL_ABSORBED,' + PREFIX + ',' + OWNER + ',' + SHIELD + ',20,999,nil'
SPELL = 'SPELL_ABSORBED,' + PREFIX + ',77,Fire,0x4,' + OWNER + ',' + SHIELD + ',50,900,1'


def run_key(*events, **options):
    rows = [HEADER, START, *events, END]
    return read_key([f'1/2/2026 00:00:{i:02}.0103  {event}\n'
                     for i, event in enumerate(rows)], **options)


class AbsorbTests(unittest.TestCase):
    def test_swing_spell_duplicate_snapshots_and_mirror(self):
        mirror = 'SWING_MISSED,' + PREFIX + ',ABSORB,nil,20'
        hits, _, meta = run_key(APPLY, APPLY, SWING, mirror, SPELL, REMOVE)
        self.assertEqual(hits, {'Creature-a': (3000, 5000)})
        a = meta['absorbs']
        self.assertEqual(a['absorb_only'], ['Creature-a'])
        self.assertEqual(a['group_total'], 70)
        x, = a['cycles']
        self.assertEqual(x['status'], 'balanced')
        self.assertEqual(x['owner'], 'Creature-b')
        self.assertEqual(x['records'], [[3000, 'Player-a', 'swing', 20],
                                        [5000, 'Player-a', '77', 50]])

    def test_partial_absorb_and_damage_control(self):
        landed = HIT.replace('SPELL_DAMAGE', 'SWING_DAMAGE_LANDED').replace(',77,Test,1', '')
        hits, _, meta = run_key(SPELL, HIT, landed)
        self.assertEqual(hits['Creature-a'], (1000, 3000))
        self.assertEqual(meta['absorbs']['absorb_only'], [])
        self.assertEqual(meta['absorbs']['group_total'], 50)
        self.assertEqual(meta['absorbs']['cycles'][0]['status'], 'incomplete')
        legacy, _, meta = run_key(SPELL, HIT, landed, damage_only=True)
        self.assertEqual(legacy['Creature-a'], (2000, 3000))
        self.assertIsNone(meta['absorbs'])

    def test_external_source_does_not_extend_group_window(self):
        hits, _, meta = run_key(APPLY, SWING.replace('0x511', '0x548'), SPELL, REMOVE)
        self.assertEqual(hits['Creature-a'], (3000, 3000))
        x, = meta['absorbs']['cycles']
        self.assertEqual((x['total'], x['group_total'], x['delta']), (70, 50, 0))

    def test_separate_applications_and_refresh(self):
        refresh = APPLY.replace('APPLIED', 'REFRESH')
        _, _, meta = run_key(APPLY, SPELL, REMOVE, APPLY, refresh, SWING, SPELL, REMOVE)
        first, second = meta['absorbs']['cycles']
        self.assertEqual((first['status'], first['delta']), ('mismatch', 20))
        self.assertEqual(second['status'], 'ambiguous')
        self.assertNotIn('delta', second)

    def test_late_and_bad_layout(self):
        late = SPELL.replace('0xa48', '0xa18')
        self.assertEqual(run_key(HIT, late)[2]['absorbs']['group_total'], 0)
        self.assertEqual(run_key(HIT, late, include_late=True)[2]['absorbs']['group_total'], 50)
        for bad in (SWING + ',extra', SPELL.replace(',50,', ',-1,'),
                    SPELL.replace(',77,', ',nil,'), SWING.replace(',20,', ',0,')):
            with self.assertRaises(ValueError):
                run_key(bad)
