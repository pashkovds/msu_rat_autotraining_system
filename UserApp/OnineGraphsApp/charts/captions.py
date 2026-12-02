"""Short chart explanations imported by plotting modules."""

# --- Comparison charts (Step 1) ---
CMP_DURATION_VS_REWARDS = (
    "Each point is one session. Very short or nearly empty sessions produce less stable rate estimates."
)
CMP_CUM_REWARDS_TIME = (
    "X-axis is cumulative training time (hours) in chronological order; Y-axis is cumulative feeder triggers."
)
CMP_TPM_ALL = (
    "Triggers per minute across all sessions. The metric is duration-normalized; marker color indicates reliability."
)
CMP_TPM_RELIABLE = (
    "Reliable sessions only (duration >= 15 min and >= 5 triggers), reducing noise from short/empty runs."
)
CMP_MEDIAN_TPM = (
    "Bars show median triggers/min for reliable sessions; whiskers show interquartile range (IQR)."
)
CMP_EFFICIENCY_VIOLIN = (
    "Chain efficiency: feeder_triggers / pedal_approaches for reliable sessions with at least one pedal approach."
)
CMP_MEDIAN_EFFICIENCY = (
    "Per-rat summary of chain efficiency using median and IQR."
)
CMP_PEDAL_PER_REWARD = (
    "Timeline sessions only. Pedal entries per reward; lower values indicate more efficient behavior."
)
CMP_TIME_VS_REWARDS = (
    "Cumulative training time (hours) versus non-cumulative per-session rewards."
)
CMP_ROLLING_MINUTE = (
    "Minute-level activity profile (rewards/min) with 5-minute smoothing; dashed line is pooled across all rats."
)
CMP_ROLLING_PROGRESS = (
    "Session time normalized to 0-100%, then rewards/min computed per progress bin with smoothing."
)

# --- Step 1 per-rat ---
S1_FEEDER_TRIGGERS = "Primary learning outcome: feeder triggers per session."
S1_TRIGGERS_PER_MIN = "Duration-normalized reward rate: feeder_triggers / duration_min."
S1_APPROACHES = "Session dynamics of left/right pedal approaches and feeder approaches."
S1_CHAIN_EFFICIENCY = "Chain efficiency: feeder_triggers / pedal_approaches."
S1_FEEDER_PER_TRIGGER = "Feeder approaches per trigger (lower is better)."
S1_STACKED_APPROACHES = "Left/right contribution to pedal approaches."
S1_FAVORITE_PEDAL = "Side preference index (R-L)/(R+L): >0 right, <0 left."
S1_PRESSES_BY_SIDE = "Left/right pedal presses per session."
S1_PRESS_CONVERSION = "Approach-to-press conversion: total_presses / pedal_approaches."
S1_PRESSES_VS_TRIGGERS = "Association between press intensity and reward count."
S1_EVENT_COUNTS = "Timeline event frequencies by session."
S1_CUM_COMMANDS = "Cumulative feeder commands within each session."
S1_UNLOCK_TO_FOOD = "Delay from feeder unlock to food command in successful chains."
S1_PEDAL_TO_FOOD = "Delay from pedal approach to food command."
S1_CHAIN_SIDE = "Which side more often starts reward-completing chains."
S1_UNLOCK_BY_CHAIN = "Unlock-to-food delay over chain index within session."
S1_FEEDER_INTERVALS = "Distribution of intervals between consecutive feeder commands."
S1_EVENT_HEATMAP = "Event density over 2-minute windows within session."

# --- Step 2 per-rat ---
S2_FEEDER_TRIGGERS = "Baseline dynamics: reward count per session."
S2_RATES = "Reward and press rates normalized by session duration."
S2_STACKED_PRESSES = "Press distribution by side (bar height = total presses)."
S2_REWARD_PER_PRESS = "Press-to-reward conversion: feeder_triggers / total_presses."
S2_PRESSES_VS_TRIGGERS = "Presses vs triggers, with y=x as one-press-one-reward reference."
S2_TRIGGERS_VS_CUM_TIME = "Per-session rewards against cumulative training time (minutes)."
S2_APPROACHES = "Press and feeder-approach dynamics by session."
S2_EFFICIENCY = "Session efficiency: (L+R presses)/(L+R approaches); y=1 means full conversion."
S2_CUM_REWARDS = "Cumulative rewards over cumulative training time."

# --- Step 3 per-rat ---
S3_LIGHT_WINDOWS = (
    "Each point is one light window. Green points indicate rewarded presses; gray points indicate no reward."
)
S3_APPROACH_LATENCY = (
    "Seconds from light-on to first pedal approach, with the configured light-window range highlighted."
)
S3_FEEDER_TRIGGERS = "Step 3 productivity: rewarded light windows per session."
S3_PRESS_SHARES = "Press share when lights are on vs off."
