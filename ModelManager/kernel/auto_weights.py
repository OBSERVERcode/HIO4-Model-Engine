"""Automatic model and icon priorities, in hundredths within one equipment and recipient."""
from collections import defaultdict


def family_weights(models, years, pinned='', inherited=(), equipment=''):
    """Return model IDs in descending priority order. All inputs are read-only."""
    if not years:
        return {}
    def order(uid):
        model = models[uid]
        return (uid in inherited, -(years[uid] // 10), not model.get('preferred_default'),
                not model.get('is_base'), -years[uid], uid)

    ranked = sorted(years, key=order)
    main = pinned if pinned in years else next(
        (uid for uid in ranked if uid not in inherited and models[uid].get('preferred_default')), ranked[0])
    # A pinned older default competes in the latest decade, without changing service years.
    decades = defaultdict(dict)
    for uid in [main] + [u for u in ranked if u != main]:
        decade = (max(years.values()) if uid == main else years[uid]) // 10 * 10
        family = models[uid].get('family_uid') or uid
        decades[decade].setdefault(family, []).append(uid)

    weights = {}
    for decade in sorted(decades, reverse=True):
        groups = list(decades[decade].values())
        if sum(map(len, groups)) > 100:
            raise ValueError(f'{equipment} {decade} 同年代型号超过 100 款，请拆分装备或调整分配')
        dense = len(groups) > 10 or any(len(group) > 10 for group in groups)
        offset = 0
        for index, group in enumerate(groups):
            if not dense:
                offset = index * 10
            # Preserve the selected default even if it is a variant.
            group.sort(key=lambda uid: (uid != main, uid in inherited, not models[uid].get('is_base'), order(uid)))
            for uid in group:
                weights[uid] = f'{decade}.{99-offset:02}'
                offset += 1
    return weights


def assign_recipients(pending, library, recipients, default_for):
    """Rank the actual destination pools. Split a group only if countries need different scores."""
    pools = defaultdict(dict)
    targets = []
    for card, rule in pending:
        tags = sorted(recipients(rule))
        targets.append(tags)
        for tag in tags:
            pool = pools[tag, card['equipment']]
            uid = card['uid']
            if uid not in pool or not card.get('inherited_from'):
                pool[uid] = card
    scores = {}
    for (tag, eq), pool in pools.items():
        years = {uid:int(library[uid].get('first_service_year') or card.get('year') or 1900)
                 for uid, card in pool.items()}
        inherited = {uid for uid, card in pool.items() if card.get('inherited_from')}
        scores[tag, eq] = family_weights(library, years, default_for(tag, eq), inherited, f'{tag}/{eq}')
    for (card, rule), tags in zip(pending, targets):
        parts = defaultdict(list)
        for tag in tags:
            weights = scores[tag, card['equipment']]
            uid = card['uid']
            parts[weights[uid], uid == next(iter(weights))].append(tag)
        for (weight, primary), subset in parts.items():
            target = rule
            if len(parts) > 1:
                target = dict(rule, countries=' '.join(subset), groups='', exclude='')
            yield dict(card, weight=weight, iconWeight=weight, default=primary), target
