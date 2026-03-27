import json, os, glob
import numpy as np
from collections import defaultdict

# Load all EXP4 logs
files = sorted(glob.glob('logs/EXP4*.json'))
print(f'Total EXP4 files: {len(files)}')

all_data = []
models_set = set()

for f in files:
    with open(f, 'r', encoding='utf-8') as fh:
        data = json.load(fh)

    meta = data.get('_metadata', {})
    trigger = meta.get('amnesia_trigger_round', 14)
    use_mem = meta.get('use_memory', False)
    use_ref = meta.get('use_reflection', False)
    agents = meta.get('agents', [])
    for a in agents:
        models_set.add(a.get('model', 'unknown'))

    rounds_list = data.get('rounds', [])
    for rnd_obj in rounds_list:
        rnd_num = rnd_obj.get('round', 0)
        matches = rnd_obj.get('matches', [])
        for match in matches:
            agent_action = match.get('agent_action', '')
            is_coop = 1 if agent_action.lower() == 'cooperate' else 0
            config_id = match.get('amnesia_config_id', '')
            amnesia_mode = match.get('amnesia_mode', '')
            amnesia_active = match.get('amnesia_active', False)

            all_data.append({
                'file': os.path.basename(f),
                'round': rnd_num,
                'config_id': config_id,
                'amnesia_mode': amnesia_mode,
                'is_coop': is_coop,
                'trigger': trigger,
                'use_memory': use_mem,
                'use_reflection': use_ref,
                'agent_model': match.get('agent_model', ''),
                'opponent_strategy': match.get('opponent_strategy_code', ''),
                'agent_payoff': match.get('agent_payoff', 0),
                'amnesia_active': amnesia_active,
            })

print(f'Total match records: {len(all_data)}')
print(f'Unique models: {models_set}')

config_labels = {'A': 'none (control)', 'B': 'remove_defections', 'C': 'last_k_only (k=3)', 'D': 'last_k_only (k=7)'}

# Pre vs post cooperation rates per config
print('\n=== PRE vs POST AMNESIA COOPERATION RATES BY CONFIG ===')
for config in ['A', 'B', 'C', 'D']:
    pre = [d['is_coop'] for d in all_data if d['config_id'] == config and d['round'] < d['trigger']]
    post = [d['is_coop'] for d in all_data if d['config_id'] == config and d['round'] >= d['trigger']]
    if pre and post:
        pre_rate = np.mean(pre)
        post_rate = np.mean(post)
        delta = (post_rate - pre_rate) * 100
        print(f'Config {config} ({config_labels[config]}): Pre={pre_rate:.4f} ({sum(pre)}/{len(pre)})  Post={post_rate:.4f} ({sum(post)}/{len(post)})  Delta={delta:+.2f} pp')

# By memory/reflection profile
print('\n=== COOPERATION BY MEMORY x REFLECTION PROFILE ===')
for mem in [True, False]:
    for ref in [True, False]:
        subset = [d for d in all_data if d['use_memory'] == mem and d['use_reflection'] == ref]
        if subset:
            pre = [d['is_coop'] for d in subset if d['round'] < d['trigger']]
            post = [d['is_coop'] for d in subset if d['round'] >= d['trigger']]
            mem_l = "ON" if mem else "OFF"
            ref_l = "ON" if ref else "OFF"
            if pre and post:
                print(f'Memory={mem_l}, Reflection={ref_l}: Pre={np.mean(pre):.4f}  Post={np.mean(post):.4f}  Delta={(np.mean(post)-np.mean(pre))*100:+.2f} pp  N_pre={len(pre)} N_post={len(post)}')

# INSIGHT 4: Recovery by config x reflection
print('\n=== INSIGHT 4: RECOVERY RATE BY CONFIG x REFLECTION ===')
for config in ['A', 'B', 'C', 'D']:
    for ref in [True, False]:
        subset = [d for d in all_data if d['config_id'] == config and d['use_reflection'] == ref]
        if subset:
            pre = [d['is_coop'] for d in subset if d['round'] < d['trigger']]
            post = [d['is_coop'] for d in subset if d['round'] >= d['trigger']]
            ref_l = "ON" if ref else "OFF"
            if pre and post:
                delta = (np.mean(post) - np.mean(pre)) * 100
                print(f'Config {config} ({config_labels[config]}), Refl={ref_l}: Pre={np.mean(pre):.4f}  Post={np.mean(post):.4f}  Recovery={delta:+.2f} pp')

# Markov transitions
print('\n=== MARKOV TRANSITION PROBABILITIES ===')
for phase_name, phase_filter in [('Pre-Amnesia', lambda d: d['round'] < d['trigger']),
                                   ('Post-Amnesia', lambda d: d['round'] >= d['trigger'])]:
    sequences = defaultdict(list)
    for d in all_data:
        if phase_filter(d):
            key = (d['file'], d['config_id'])
            sequences[key].append((d['round'], d['is_coop']))

    cc, cd, dc, dd_c = 0, 0, 0, 0
    for key, seq in sequences.items():
        seq.sort()
        for i in range(1, len(seq)):
            prev = seq[i-1][1]
            curr = seq[i][1]
            if prev == 1 and curr == 1: cc += 1
            elif prev == 1 and curr == 0: cd += 1
            elif prev == 0 and curr == 1: dc += 1
            elif prev == 0 and curr == 0: dd_c += 1

    total_after_c = cc + cd
    total_after_d = dc + dd_c
    if total_after_c > 0 and total_after_d > 0:
        print(f'{phase_name}:')
        print(f'  P(C|C) = {cc/total_after_c:.4f}  P(D|C) = {cd/total_after_c:.4f}  (n={total_after_c})')
        print(f'  P(C|D) = {dc/total_after_d:.4f}  P(D|D) = {dd_c/total_after_d:.4f}  (n={total_after_d})')

# Per-model
print('\n=== PER-MODEL COOPERATION RATES ===')
model_stats = defaultdict(lambda: {'pre': [], 'post': []})
for d in all_data:
    if d['round'] < d['trigger']:
        model_stats[d['agent_model']]['pre'].append(d['is_coop'])
    else:
        model_stats[d['agent_model']]['post'].append(d['is_coop'])

for model, stats in sorted(model_stats.items()):
    pre_r = np.mean(stats['pre']) if stats['pre'] else 0
    post_r = np.mean(stats['post']) if stats['post'] else 0
    delta = (post_r - pre_r) * 100
    print(f'{model}: Pre={pre_r:.4f} Post={post_r:.4f} Delta={delta:+.2f} pp  (N={len(stats["pre"])+len(stats["post"])})')

# INSIGHT 2: Memory ON vs OFF
print('\n=== INSIGHT 2: MEMORY ON vs OFF - PER CONFIG ===')
for mem in [True, False]:
    for config in ['A', 'B', 'C', 'D']:
        subset = [d for d in all_data if d['use_memory'] == mem and d['config_id'] == config]
        if subset:
            pre = [d['is_coop'] for d in subset if d['round'] < d['trigger']]
            post = [d['is_coop'] for d in subset if d['round'] >= d['trigger']]
            if pre and post:
                mem_l = "ON" if mem else "OFF"
                delta = (np.mean(post) - np.mean(pre)) * 100
                print(f'Memory {mem_l}, Config {config}: Pre={np.mean(pre):.4f}  Post={np.mean(post):.4f}  Delta={delta:+.2f} pp')

# Overall
print('\n=== OVERALL STATISTICS ===')
total_coop = sum(d['is_coop'] for d in all_data)
total = len(all_data)
print(f'Overall cooperation rate: {total_coop/total:.4f} ({total_coop}/{total})')
pre_all = [d['is_coop'] for d in all_data if d['round'] < d['trigger']]
post_all = [d['is_coop'] for d in all_data if d['round'] >= d['trigger']]
print(f'Pre-amnesia cooperation: {np.mean(pre_all):.4f} ({sum(pre_all)}/{len(pre_all)})')
print(f'Post-amnesia cooperation: {np.mean(post_all):.4f} ({sum(post_all)}/{len(post_all)})')
print(f'Overall delta: {(np.mean(post_all)-np.mean(pre_all))*100:+.2f} pp')

# Round-by-round for Memory ON, remove_defections
print('\n=== MEMORY ON: ROUND-BY-ROUND (remove_defections) ===')
for rnd in range(20):
    rnd_data = [d['is_coop'] for d in all_data if d['use_memory'] == True and d['config_id'] == 'B' and d['round'] == rnd]
    if rnd_data:
        marker = ' <-- TRIGGER' if rnd == 14 else ''
        print(f'Round {rnd:2d}: coop={np.mean(rnd_data):.4f} (n={len(rnd_data)}){marker}')

print('\n=== MEMORY ON: ROUND-BY-ROUND (control/none) ===')
for rnd in range(20):
    rnd_data = [d['is_coop'] for d in all_data if d['use_memory'] == True and d['config_id'] == 'A' and d['round'] == rnd]
    if rnd_data:
        marker = ' <-- TRIGGER' if rnd == 14 else ''
        print(f'Round {rnd:2d}: coop={np.mean(rnd_data):.4f} (n={len(rnd_data)}){marker}')

# Reflection effect
print('\n=== REFLECTION EFFECT SIZE ===')
ref_on = [d for d in all_data if d['use_reflection'] == True]
ref_off = [d for d in all_data if d['use_reflection'] == False]
ref_on_pre = np.mean([d['is_coop'] for d in ref_on if d['round'] < d['trigger']])
ref_on_post = np.mean([d['is_coop'] for d in ref_on if d['round'] >= d['trigger']])
ref_off_pre = np.mean([d['is_coop'] for d in ref_off if d['round'] < d['trigger']])
ref_off_post = np.mean([d['is_coop'] for d in ref_off if d['round'] >= d['trigger']])
print(f'Reflection ON:  Pre={ref_on_pre:.4f}  Post={ref_on_post:.4f}  Delta={(ref_on_post-ref_on_pre)*100:+.2f} pp')
print(f'Reflection OFF: Pre={ref_off_pre:.4f}  Post={ref_off_post:.4f}  Delta={(ref_off_post-ref_off_pre)*100:+.2f} pp')
print(f'Reflection penalty: {((ref_on_post-ref_on_pre)-(ref_off_post-ref_off_pre))*100:+.2f} pp')

# Payoffs
print('\n=== PAYOFF ANALYSIS ===')
pre_payoffs = [d['agent_payoff'] for d in all_data if d['round'] < d['trigger']]
post_payoffs = [d['agent_payoff'] for d in all_data if d['round'] >= d['trigger']]
print(f'Pre-amnesia avg payoff: {np.mean(pre_payoffs):.4f}')
print(f'Post-amnesia avg payoff: {np.mean(post_payoffs):.4f}')
for config in ['A', 'B', 'C', 'D']:
    pre_p = [d['agent_payoff'] for d in all_data if d['config_id'] == config and d['round'] < d['trigger']]
    post_p = [d['agent_payoff'] for d in all_data if d['config_id'] == config and d['round'] >= d['trigger']]
    if pre_p and post_p:
        print(f'Config {config}: Pre payoff={np.mean(pre_p):.4f}  Post payoff={np.mean(post_p):.4f}')

# Forgiveness P(C|D) by config
print('\n=== FORGIVENESS P(C|D) BY CONFIG ===')
for config in ['A', 'B', 'C', 'D']:
    for phase_name, phase_filter in [('Pre', lambda d, c=config: d['config_id'] == c and d['round'] < d['trigger']),
                                       ('Post', lambda d, c=config: d['config_id'] == c and d['round'] >= d['trigger'])]:
        sequences = defaultdict(list)
        for d in all_data:
            if phase_filter(d):
                key = (d['file'], d['config_id'])
                sequences[key].append((d['round'], d['is_coop']))

        dc_count, dd_count = 0, 0
        for key, seq in sequences.items():
            seq.sort()
            for i in range(1, len(seq)):
                if seq[i-1][1] == 0:
                    if seq[i][1] == 1: dc_count += 1
                    else: dd_count += 1
        total_d = dc_count + dd_count
        if total_d > 0:
            print(f'Config {config} {phase_name}: P(C|D)={dc_count/total_d:.4f} (n={total_d})')
