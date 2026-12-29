#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pure deterministic guard, position-sizing, and action-envelope helpers.

Extracted from ``decision_context`` to keep validation, staleness guards, and
exposure-envelope rules modular, self-contained, and free of persistence or
network side effects.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable


TW_TZ = timezone(timedelta(hours=8))
OFF_REFERENCE_MIN_PCT = 2.0
OPTIONS_OFF_SPOT_PCT = 3.0
REQUIRED_RISK_PROFILE = (
    'baseGrossExposure', 'maxGrossExposure', 'maxLeverage', 'maxSingleNameWeight',
    'maxSectorWeight', 'maxPortfolioBeta', 'maxDailyVaR', 'investmentHorizon',
)


def _number(value: Any) -> float | None:
    """Convert *value* to a finite float, or return ``None`` if invalid."""
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (TypeError, ValueError):
        return None


def _clamp(value: float, lo: float = -1.0, hi: float = 1.0) -> float:
    """Clamp *value* to the closed interval ``[lo, hi]``."""
    return max(lo, min(hi, float(value)))


def _trading_day_checker(
    session_calendar: dict[str, Any] | None,
) -> Callable[[date], bool]:
    """Return a predicate indicating whether a given date is a TWSE trading day.

    Uses the loaded exchange session calendar for covered years; otherwise falls
    back to weekdays excluding ``closed`` dates plus explicit ``opened`` dates.
    """
    calendar = session_calendar or {}
    closed = set(calendar.get('closed') or [])
    opened = set(calendar.get('opened') or [])
    sessions = set(calendar.get('sessions') or [])
    covered_years = set(calendar.get('coveredYears') or [])

    def trading_day(day: date) -> bool:
        key = day.isoformat()
        if day.year in covered_years:
            return key in sessions
        return key not in closed and (day.weekday() < 5 or key in opened)

    return trading_day


def _completed_trading_day(
    local: datetime,
    trading_day: Callable[[date], bool],
    cutoff_minutes: int,
) -> date:
    """Return the most recent trading day whose *cutoff_minutes* has elapsed."""
    day = local.date()
    if local.hour * 60 + local.minute < cutoff_minutes:
        day -= timedelta(days=1)
    for _ in range(370):
        if trading_day(day):
            return day
        day -= timedelta(days=1)
    return day


def _live_reference(
    twii: dict[str, Any],
    txf: dict[str, Any],
    source_quality: dict[str, Any],
) -> dict[str, Any] | None:
    """Return the freshest usable live reference price across TWII and TXF."""
    live = None
    for name, quote in (('twii', twii), ('txf', txf)):
        info = source_quality.get(name) or {}
        price = _number((quote or {}).get('price'))
        if info.get('status') in ('observed', 'completed_session') and price and info.get('asOf'):
            if live is None or str(info['asOf']) > str(live['asOf']):
                live = {
                    'symbol': '^TWII' if name == 'twii' else '__TXF__',
                    'price': price,
                    'asOf': info['asOf'],
                    'status': info['status'],
                }
    return live


def _guard_options_structure(
    options_structure: dict[str, Any] | None,
    twii: dict[str, Any],
    txf: dict[str, Any],
    source_quality: dict[str, Any],
) -> dict[str, Any]:
    """Guard EOD TXO structure against large live-spot deviations.

    Options chain OI/gamma/vega data are official day-session EOD snapshots.
    When live price deviates beyond ``OPTIONS_OFF_SPOT_PCT`` from the chain's
    reference spot, mark ``offReference`` and disable modeled scenarios while
    preserving observed facts for reading.
    """
    out = dict(options_structure or {})
    spot = _number((out.get('observed') or {}).get('spot'))
    live = _live_reference(twii, txf, source_quality)
    if not spot or not live:
        return out
    deviation = (live['price'] / spot - 1.0) * 100.0
    quality = dict(out.get('quality') or {})
    quality.update(
        liveReference=live,
        liveDeviationPct=round(deviation, 2),
        spotDeviationThresholdPct=OPTIONS_OFF_SPOT_PCT,
        offReference=abs(deviation) >= OPTIONS_OFF_SPOT_PCT,
    )
    if quality['offReference']:
        quality['warnings'] = list(
            dict.fromkeys([*(quality.get('warnings') or []), 'LIVE_PRICE_FAR_FROM_CHAIN_SPOT'])
        )
        modeled = dict(out.get('modeled') or {})
        if modeled.get('eligible'):
            modeled['eligible'] = False
            modeled['disabledReason'] = 'live_price_far_from_chain_spot'
        out['modeled'] = modeled
    out['quality'] = quality
    return out


def _guard_key_levels(
    key_levels: dict[str, Any] | None,
    twii: dict[str, Any],
    txf: dict[str, Any],
    source_quality: dict[str, Any],
    now: datetime,
    session_calendar: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate key levels for session freshness and live-price proximity.

    1. ``referenceDate`` must match the latest completed trading session
       (previous session before 18:00, current session after 18:00), else
       marked ``stale``.
    2. When live reference price deviates from ``referenceBar.close`` by at
       least ``max(2%, 2 * ATR%)``, mark ``offReference`` so levels remain
       readable without generating actionable R1/S1 decision conditions.
    """
    out = dict(key_levels or {})
    quality = dict(out.get('quality') or {})
    out['quality'] = quality
    local = now.astimezone(TW_TZ)
    ref_date = out.get('referenceDate')
    if ref_date:
        expected = _completed_trading_day(
            local, _trading_day_checker(session_calendar), 1080
        ).isoformat()
        quality['expectedReferenceDate'] = expected
        if str(ref_date) < expected and not quality.get('stale'):
            quality['stale'] = True
            quality['reason'] = 'reference_not_latest_completed_session'
    bar = out.get('referenceBar') or {}
    close = _number(bar.get('close'))
    live = _live_reference(twii, txf, source_quality)
    if live and close:
        deviation = (live['price'] / close - 1.0) * 100.0
        atr_pct = _number((out.get('atr') or {}).get('pct')) or 0.0
        threshold = max(OFF_REFERENCE_MIN_PCT, 2.0 * atr_pct)
        quality['liveReference'] = live
        quality['liveDeviationPct'] = round(deviation, 2)
        quality['deviationThresholdPct'] = round(threshold, 2)
        quality['offReference'] = abs(deviation) >= threshold
    quality['levelsActionable'] = not quality.get('stale') and not quality.get('offReference', False)
    return out


def _position_range(
    regime_id: str,
    confidence: float,
    key_levels: dict[str, Any],
    risk_profile: dict[str, Any] | None,
    portfolio: dict[str, Any] | None,
    exposure: dict[str, Any] | None = None,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Compute the bounded gross exposure range and active constraint tags."""
    if not isinstance(risk_profile, dict):
        return None, ['risk_profile_not_configured']
    missing = [k for k in REQUIRED_RISK_PROFILE if risk_profile.get(k) in (None, '')]
    if missing:
        return None, ['risk_profile_missing:' + ','.join(missing)]
    parsed = {
        k: _number(risk_profile.get(k))
        for k in REQUIRED_RISK_PROFILE
        if k != 'investmentHorizon'
    }
    if any(v is None for v in parsed.values()):
        return None, ['risk_profile_invalid_numeric']
    base = parsed['baseGrossExposure']
    max_gross = parsed['maxGrossExposure']
    max_leverage = parsed['maxLeverage']
    horizon = risk_profile.get('investmentHorizon')
    valid_limits = (
        0 <= base <= max_gross and max_gross > 0 and max_leverage > 0
        and 0 < parsed['maxSingleNameWeight'] <= 100
        and 0 < parsed['maxSectorWeight'] <= 100
        and 0 < parsed['maxPortfolioBeta'] <= 10
        and 0 < parsed['maxDailyVaR'] <= 100
        and isinstance(horizon, str) and 1 <= len(horizon.strip()) <= 32
    )
    if not valid_limits:
        return None, ['risk_profile_invalid_exposure']
    if regime_id == 'INSUFFICIENT_DATA':
        return None, ['insufficient_data_no_position_range']

    is_observation_pool = bool(portfolio and portfolio.get('kind') == 'observation_pool')
    if portfolio and portfolio.get('available') is False and not is_observation_pool:
        return None, ['portfolio_overlay_unavailable']
    regime_multiplier = {
        'BROAD_RISK_ON': 1.0, 'NARROW_RALLY': 0.75, 'RECOVERY_ATTEMPT': 0.60,
        'CONFLICT': 0.50, 'DEFENSIVE_RISK_OFF': 0.25, 'CAPITULATION': 0.15,
        'INSUFFICIENT_DATA': 0.0,
    }[regime_id]
    key_levels_stale = bool(((key_levels or {}).get('quality') or {}).get('stale'))
    volatility = (key_levels or {}).get('volatility') or {}
    state_ratio = None if key_levels_stale else _number(volatility.get('stateToForecastRatio'))
    atr_pct = None if key_levels_stale else _number(((key_levels or {}).get('atr') or {}).get('pct'))
    # Exposure Lab v3 governance: short-horizon volatility and ATR are health
    # observations only.  They may require a review or add an action
    # restriction, but cannot silently resize the published position range.
    volatility_multiplier = 1.0
    confidence_multiplier = 0.65 + 0.35 * _clamp(confidence, 0.0, 1.0)
    target = base * regime_multiplier * volatility_multiplier * confidence_multiplier
    cap = min(max_gross, max_leverage * 100.0)
    constraints: list[str] = ['key_levels_stale'] if key_levels_stale else []
    if ((key_levels or {}).get('quality') or {}).get('offReference') and not key_levels_stale:
        constraints.append('key_levels_off_reference')
    research_ceiling = _number((exposure or {}).get('selectedResearchCeilingPct'))
    if research_ceiling is not None and research_ceiling < cap:
        cap = research_ceiling
        constraints.append('exposure_lab_research_cap')
    if portfolio and not is_observation_pool:
        beta = _number(portfolio.get('portfolioBeta'))
        var95 = _number(portfolio.get('var95DailyPct'))
        max_beta = _number(risk_profile.get('maxPortfolioBeta'))
        max_var = _number(risk_profile.get('maxDailyVaR'))
        risk_scale = 1.0
        if beta is not None and max_beta not in (None, 0) and beta > max_beta:
            risk_scale = min(risk_scale, max_beta / beta)
            constraints.append('portfolio_beta_cap')
        if var95 is not None and max_var not in (None, 0) and var95 > max_var:
            risk_scale = min(risk_scale, max_var / var95)
            constraints.append('portfolio_var_cap')
        if risk_scale < 1.0:
            cap *= risk_scale
        max_single = _number(portfolio.get('maxSingleNameWeightPct'))
        max_single_cfg = _number(risk_profile.get('maxSingleNameWeight'))
        if max_single is not None and max_single_cfg is not None and max_single > max_single_cfg:
            constraints.append('single_name_over_limit')
        sec = _number(portfolio.get('topSectorWeightPct'))
        sec_cfg = _number(risk_profile.get('maxSectorWeight'))
        if sec is not None and sec_cfg is not None and sec > sec_cfg:
            constraints.append('sector_over_limit')
        look_through = portfolio.get('lookThrough') or {}
        effective_gross = _number(look_through.get('effectiveGrossExposurePct'))
        if effective_gross is not None and effective_gross > max_gross:
            constraints.append('current_effective_gross_over_limit')
        tsmc_exposure = _number(look_through.get('tsmcEconomicExposurePct'))
        if tsmc_exposure is not None and max_single_cfg is not None and tsmc_exposure > max_single_cfg:
            constraints.append('lookthrough_tsmc_over_limit')
    elif is_observation_pool:
        constraints.append('observation_pool_not_risk_overlay')
    else:
        constraints.append('portfolio_not_provided')
    target = min(target, cap)
    return {
        'lowerPct': round(max(0.0, target * 0.90), 1),
        'targetPct': round(max(0.0, target), 1),
        'upperPct': round(max(0.0, min(target * 1.10, cap)), 1),
        'formula': 'min(base × regime × confidence, Risk Profile caps, Exposure Lab monthly research ceiling)',
        'multipliers': {
            'regime': regime_multiplier,
            'stateVolatility': volatility_multiplier,
            'stateVolatilityApplied': False,
            'observedStateToForecastRatio': round(state_ratio, 4) if state_ratio is not None else None,
            'observedAtrPct': round(atr_pct, 4) if atr_pct is not None else None,
            'dataConfidence': round(confidence_multiplier, 4),
        },
        'capPct': round(cap, 1),
        'researchCeilingPct': round(research_ceiling, 1) if research_ceiling is not None else None,
    }, constraints


def _action_envelope(
    regime_id: str,
    divergences: list[dict[str, Any]],
    key_levels: dict[str, Any],
    confidence: float,
    risk_profile: dict[str, Any] | None,
    portfolio: dict[str, Any] | None,
    exposure: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the deterministic posture, action lists, controls, and position range."""
    catalog = {
        'BROAD_RISK_ON': ('ALLOW_MEASURED_RISK', ['HOLD', 'ADD_RISK_WITHIN_LIMITS'], ['CHASE_GAP_UP'], []),
        'NARROW_RALLY': ('LIMIT_NEW_RISK', ['HOLD', 'ROTATE_TO_LOWER_BETA'], ['ADD_LEVERAGE', 'CHASE_GAP_UP'], []),
        'RECOVERY_ATTEMPT': ('PROBE_WITH_CONFIRMATION', ['HOLD', 'SMALL_PROBE'], ['ADD_LEVERAGE'], ['CHASE_GAP_UP']),
        'CONFLICT': ('WAIT_FOR_CONFIRMATION', ['HOLD', 'REVIEW_HEDGE'], ['ADD_DIRECTIONAL_RISK', 'ADD_LEVERAGE'], []),
        'DEFENSIVE_RISK_OFF': (
            'DEFENSIVE',
            ['REDUCE_CONCENTRATION', 'REVIEW_HEDGE'],
            ['ADD_RISK', 'ADD_LEVERAGE'],
            ['AVERAGE_DOWN_WITHOUT_CONFIRMATION'],
        ),
        'CAPITULATION': (
            'PRESERVE_LIQUIDITY',
            ['REVIEW_LIQUIDITY', 'WAIT_FOR_REPAIR'],
            ['ADD_RISK'],
            ['TREAT_OVERSOLD_AS_BUY_SIGNAL'],
        ),
        'INSUFFICIENT_DATA': (
            'NO_NEW_DIRECTION',
            ['REVIEW_DATA_QUALITY'],
            ['ADD_DIRECTIONAL_RISK'],
            ['PUBLISH_POSITION_PERCENTAGE'],
        ),
    }
    posture, allowed, restricted, prohibited = catalog[regime_id]
    key_levels_stale = bool(((key_levels or {}).get('quality') or {}).get('stale'))
    levels_actionable = ((key_levels or {}).get('quality') or {}).get('levelsActionable', True) is not False
    levels = {} if (key_levels_stale or not levels_actionable) else ((key_levels or {}).get('levels') or {})
    confirmation = [d.get('confirmation') for d in divergences if d.get('confirmation')]
    invalidation = [d.get('invalidation') for d in divergences if d.get('invalidation')]
    if levels.get('r1') is not None:
        confirmation.append(f"加權指數守穩 R1 {levels['r1']:.2f}")
    if levels.get('s1') is not None:
        invalidation.append(f"加權指數收破 S1 {levels['s1']:.2f}")
    exposure = exposure or {}
    benchmark_rows = exposure.get('benchmarks') or {}
    selected_benchmark = exposure.get('selectedBenchmarkId')
    selected_rows = (
        list(benchmark_rows.values())
        if selected_benchmark == 'MIXED'
        else [benchmark_rows.get(selected_benchmark) or {}]
    )
    benchmark_states = {(row or {}).get('status') for row in selected_rows}
    if (
        benchmark_states & {'NO_2X_EDGE', 'INDETERMINATE', 'RESEARCH_DATA_INCOMPLETE'}
        and 'ADD_LEVERAGE' not in restricted
    ):
        restricted = [*restricted, 'ADD_LEVERAGE']
    position_range, constraints = _position_range(
        regime_id, confidence, key_levels or {}, risk_profile, portfolio, exposure
    )
    mandatory_controls = []
    breadth_guard = next(
        (
            d for d in divergences
            if d.get('id') == 'INDEX_UP_BREADTH_DOWN' and (_number(d.get('confidence')) or 0) > 0.70
        ),
        None,
    )
    if breadth_guard:
        restricted = [x for x in restricted if x != 'CHASE_GAP_UP']
        if 'ADD_LEVERAGE' not in restricted:
            restricted = [*restricted, 'ADD_LEVERAGE']
        if 'CHASE_GAP_UP' not in prohibited:
            prohibited = [*prohibited, 'CHASE_GAP_UP']
        mandatory_controls = [
            {
                'id': 'LIMIT_NEW_LEVERAGE',
                'action': 'ADD_LEVERAGE',
                'state': 'RED',
                'enforcement': 'RESTRICTED',
                'reason': '指數與廣度背離信心高於 70%',
            },
            {
                'id': 'NO_GAP_CHASING',
                'action': 'CHASE_GAP_UP',
                'state': 'RED',
                'enforcement': 'PROHIBITED',
                'reason': '權值集中盤禁止把指數強勢外推至非主流個股',
            },
        ]
        constraints = [*constraints, 'breadth_divergence_risk_lock']
    weekly_health = (exposure or {}).get('weeklyHealth') or {}
    weekly_flags = set(weekly_health.get('flags') or [])
    if weekly_flags & {'short_vol_elevated', 'margin_elevated_and_rising', 'core_anchor_move'}:
        if 'ADD_LEVERAGE' not in restricted:
            restricted = [*restricted, 'ADD_LEVERAGE']
        constraints = [*constraints, 'exposure_weekly_health_monitor']
        if weekly_health.get('reviewRequired'):
            mandatory_controls = [
                *mandatory_controls,
                {
                    'id': 'REVIEW_CORE_ASSUMPTIONS',
                    'action': 'REVIEW_CORE_ASSUMPTIONS',
                    'state': 'AMBER',
                    'enforcement': 'REQUIRED_REVIEW',
                    'reason': '週度健康層只要求複查；不得直接改寫月度核心曝險',
                },
            ]
    return {
        'posture': posture,
        'allowed': list(allowed),
        'restricted': list(restricted),
        'prohibited': list(prohibited),
        'rationale': [d['id'].lower() for d in divergences],
        'confirmation': list(dict.fromkeys(confirmation))[:6],
        'invalidation': list(dict.fromkeys(invalidation))[:6],
        'positionRange': position_range,
        'constraints': list(dict.fromkeys(constraints)),
        'mandatoryControls': mandatory_controls,
    }


__all__ = [
    'OFF_REFERENCE_MIN_PCT',
    'OPTIONS_OFF_SPOT_PCT',
    'REQUIRED_RISK_PROFILE',
    'TW_TZ',
    '_action_envelope',
    '_clamp',
    '_completed_trading_day',
    '_guard_key_levels',
    '_guard_options_structure',
    '_live_reference',
    '_number',
    '_position_range',
    '_trading_day_checker',
]
