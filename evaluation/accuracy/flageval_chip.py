"""FlagEval chip labels and their binding to an observed model-service manifest."""

import re


CHIP_POLICY_VERSION = 1
CHIP_SPEC_URL = "https://jwolpxeehx.feishu.cn/wiki/P3dPwwlzIidK1ekez1KcQhHtnrc"

# Local aliases identify a vendor; the source specifies Vendor-Chip, not a chip enum.
# Never infer a chip model from a Host, region, or vendor alone.
PLATFORMS = {
    "nvidia": ("nvidia",),
    "metax": ("metax", "沐曦"),
    "ppu": ("ppu", "thead", "t-head", "t-head ppu", "平头哥"),
    "ascend": ("ascend", "huawei", "huawei ascend", "华为"),
    "mthreads": ("mthreads", "moorethreads", "moore threads", "摩尔线程"),
    "hygon": ("hygon", "海光"),
}
VENDORS = {
    "nvidia": ("Nvidia",),
    "metax": ("MetaX", "沐曦"),
    "ppu": ("T-Head", "THead", "平头哥"),
    "ascend": ("Huawei", "华为"),
    "mthreads": ("MooreThreads", "MThreads", "摩尔线程"),
    "hygon": ("Hygon", "海光"),
}


def normalized(value):
    return "".join(ch.lower() for ch in value if ch.isalnum())


def validate_chip(value):
    """Require an explicit Vendor-Chip label; do not use the platform's H100 default."""
    if (not isinstance(value, str) or not 3 <= len(value) <= 128
            or not re.fullmatch(r"[^\W_][\w.+]*(?:-[^\W_][\w.+]*)+", value)
            or normalized(value) in {normalized(alias) for aliases in PLATFORMS.values() for alias in aliases}):
        raise ValueError("chip must explicitly use Vendor-Chip format, e.g. Nvidia-H100; "
                         "a missing chip, vendor-only label, whitespace or placeholder is invalid")
    return value


def validate_service_chip(chip, service):
    """Match a label against the actual platform/model recorded by the caller.

    Raw device labels may include vendor, capacity or a board suffix. Match model
    prefixes after optional vendor/platform tokens, never C55 inside C550 or an
    isolated memory-capacity token later in the label.
    This validates a manifest; it does not remotely discover hardware.
    """
    validate_chip(chip)
    context = service.get("performance_context")
    if not isinstance(context, dict):
        raise ValueError("chip validation requires an observed performance_context")
    platform, device = context.get("platform"), context.get("device_model")
    if (not isinstance(platform, str) or not platform.strip()
            or not isinstance(device, str) or not device.strip() or len(device) > 512):
        raise ValueError("chip validation requires the observed platform and device_model")
    key = next((key for key, aliases in PLATFORMS.items()
                if normalized(platform) in {normalized(alias) for alias in aliases}), None)
    if key is None:
        raise ValueError("chip validation has no verified vendor mapping for the observed platform")
    for vendor_platform, aliases in VENDORS.items():
        if vendor_platform != key and any(
                re.match(re.escape(alias) + r"(?:[\s_-]|$)", device, flags=re.IGNORECASE) for alias in aliases):
            raise ValueError("observed device_model vendor contradicts the service platform")
    prefix = next((alias for alias in sorted(VENDORS[key], key=len, reverse=True)
                   if chip.casefold().startswith(alias.casefold() + "-")), None)
    if prefix is None:
        raise ValueError("chip vendor differs from the observed service platform")
    model = normalized(chip[len(prefix) + 1:])
    if model in {normalized(alias) for aliases in PLATFORMS.values() for alias in aliases}:
        raise ValueError("chip must name a device model, not repeat a vendor or platform")
    tokens = [normalized(token) for token in re.findall(r"[^\W_]+", device)]
    aliases = {normalized(alias) for alias in (*PLATFORMS[key], *VENDORS[key])}
    starts = {0} | {end for end in range(1, len(tokens)) if "".join(tokens[:end]) in aliases}
    if not model or not any(model == "".join(tokens[start:end])
                            for start in starts for end in range(start + 1, len(tokens) + 1)):
        raise ValueError("chip model differs from the observed service device_model")
    return chip
