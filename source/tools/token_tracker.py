"""Token usage tracking for Claude Agent SDK calls."""
from datetime import datetime
from typing import Any, Dict


class TokenTracker:
    """Tracks token usage across phases (generation, validation, etc.)."""

    def __init__(self):
        self._current_phase = "generation"
        self._start_time: datetime = None
        self.usage = self._empty()

    @staticmethod
    def _empty() -> Dict[str, Any]:
        return {
            "summary": {
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_tokens": 0,
                "total_cache_read_tokens": 0,
                "total_cache_write_tokens": 0,
                "total_cost_usd": 0.0,
                "total_duration_ms": 0,
                "total_api_calls": 0,
            },
            "by_phase": {
                "generation": {
                    "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
                    "cache_read_tokens": 0, "cache_write_tokens": 0,
                    "cost_usd": 0.0, "duration_ms": 0, "api_calls": 0,
                },
                "validation": {
                    "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
                    "cache_read_tokens": 0, "cache_write_tokens": 0,
                    "cost_usd": 0.0, "duration_ms": 0, "api_calls": 0,
                },
            },
            "api_call_history": [],
            "cache_stats": {
                "total_cache_read": 0,
                "total_cache_write": 0,
                "cache_hit_rate": 0.0,
            },
            "timing": {
                "start_time": None,
                "end_time": None,
                "wall_clock_seconds": 0.0,
            },
        }

    def reset(self):
        self._current_phase = "generation"
        self._start_time = datetime.now()
        self.usage = self._empty()
        self.usage["timing"]["start_time"] = self._start_time.isoformat()

    def set_phase(self, phase: str):
        if phase not in self.usage["by_phase"]:
            self.usage["by_phase"][phase] = {
                "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
                "cache_read_tokens": 0, "cache_write_tokens": 0,
                "cost_usd": 0.0, "duration_ms": 0, "api_calls": 0,
            }
        self._current_phase = phase

    def update_from_message(self, message):
        """Extract token data from a ResultMessage and update counters."""
        input_tokens = 0
        output_tokens = 0
        cache_read = 0
        cache_write = 0
        cost_usd = 0.0
        duration_ms = 0
        model_name = None

        if hasattr(message, 'input_tokens') and message.input_tokens:
            input_tokens = message.input_tokens
        if hasattr(message, 'output_tokens') and message.output_tokens:
            output_tokens = message.output_tokens

        if hasattr(message, 'usage') and message.usage:
            usage = message.usage
            if isinstance(usage, dict):
                input_tokens = usage.get('input_tokens', 0) or 0
                output_tokens = usage.get('output_tokens', 0) or 0
                cache_read = usage.get('cache_read_input_tokens', 0) or usage.get('cache_creation_input_tokens', 0) or 0
                cache_write = usage.get('cache_creation_input_tokens', 0) or 0
                if input_tokens == 0:
                    input_tokens = usage.get('prompt_tokens', 0) or usage.get('total_input_tokens', 0) or 0
                if output_tokens == 0:
                    output_tokens = usage.get('completion_tokens', 0) or usage.get('total_output_tokens', 0) or 0
            else:
                if hasattr(usage, 'input_tokens') and usage.input_tokens:
                    input_tokens = usage.input_tokens
                if hasattr(usage, 'output_tokens') and usage.output_tokens:
                    output_tokens = usage.output_tokens
                if hasattr(usage, 'cache_read_input_tokens') and usage.cache_read_input_tokens:
                    cache_read = usage.cache_read_input_tokens
                if hasattr(usage, 'cache_creation_input_tokens') and usage.cache_creation_input_tokens:
                    cache_write = usage.cache_creation_input_tokens

        if hasattr(message, 'total_cost_usd') and message.total_cost_usd:
            cost_usd = message.total_cost_usd
        if hasattr(message, 'duration_ms') and message.duration_ms:
            duration_ms = message.duration_ms
        if hasattr(message, 'model') and message.model:
            model_name = message.model

        total_tokens = input_tokens + output_tokens

        call_record = {
            "call_number": len(self.usage["api_call_history"]) + 1,
            "phase": self._current_phase,
            "timestamp": datetime.now().isoformat(),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "cache_read_tokens": cache_read,
            "cache_write_tokens": cache_write,
            "cost_usd": cost_usd,
            "duration_ms": duration_ms,
            "model": model_name,
            "session_id": getattr(message, 'session_id', None),
        }
        self.usage["api_call_history"].append(call_record)

        phase = self._current_phase
        ph = self.usage["by_phase"][phase]
        ph["input_tokens"] += input_tokens
        ph["output_tokens"] += output_tokens
        ph["total_tokens"] += total_tokens
        ph["cache_read_tokens"] += cache_read
        ph["cache_write_tokens"] += cache_write
        ph["cost_usd"] += cost_usd
        ph["duration_ms"] += duration_ms
        ph["api_calls"] += 1

        s = self.usage["summary"]
        s["total_input_tokens"] += input_tokens
        s["total_output_tokens"] += output_tokens
        s["total_tokens"] += total_tokens
        s["total_cache_read_tokens"] += cache_read
        s["total_cache_write_tokens"] += cache_write
        s["total_cost_usd"] += cost_usd
        s["total_duration_ms"] += duration_ms
        s["total_api_calls"] += 1

        self.usage["cache_stats"]["total_cache_read"] += cache_read
        self.usage["cache_stats"]["total_cache_write"] += cache_write
        total_input = s["total_input_tokens"]
        if total_input > 0:
            self.usage["cache_stats"]["cache_hit_rate"] = (
                self.usage["cache_stats"]["total_cache_read"] / total_input
            )

    def finalize(self):
        end_time = datetime.now()
        self.usage["timing"]["end_time"] = end_time.isoformat()
        if self._start_time:
            self.usage["timing"]["wall_clock_seconds"] = (
                end_time - self._start_time
            ).total_seconds()

    def merge(self, other: "TokenTracker"):
        """Merge another tracker's usage into this one (for combining agents)."""
        for k, v in other.usage["summary"].items():
            self.usage["summary"][k] += v
        for phase, ph in other.usage["by_phase"].items():
            if phase not in self.usage["by_phase"]:
                self.usage["by_phase"][phase] = {k: 0 for k in ph}
            for k, v in ph.items():
                self.usage["by_phase"][phase][k] += v
        self.usage["api_call_history"].extend(other.usage["api_call_history"])
        self.usage["cache_stats"]["total_cache_read"] += other.usage["cache_stats"]["total_cache_read"]
        self.usage["cache_stats"]["total_cache_write"] += other.usage["cache_stats"]["total_cache_write"]
        total_input = self.usage["summary"]["total_input_tokens"]
        if total_input > 0:
            self.usage["cache_stats"]["cache_hit_rate"] = (
                self.usage["cache_stats"]["total_cache_read"] / total_input
            )

    def to_dict(self) -> Dict[str, Any]:
        return self.usage

    def summary(self) -> str:
        s = self.usage["summary"]
        gen = self.usage["by_phase"].get("generation", {})
        val = self.usage["by_phase"].get("validation", {})
        cache = self.usage["cache_stats"]
        timing = self.usage["timing"]

        wall_clock = timing.get("wall_clock_seconds", 0)
        if wall_clock == 0 and self._start_time:
            wall_clock = (datetime.now() - self._start_time).total_seconds()

        lines = [
            "",
            "=" * 60,
            "TOKEN USAGE SUMMARY (DETAILED)",
            "=" * 60,
            "",
            "TOTALS:",
            f"  API Calls:          {s['total_api_calls']:,}",
            f"  Input Tokens:       {s['total_input_tokens']:,}",
            f"  Output Tokens:      {s['total_output_tokens']:,}",
            f"  Total Tokens:       {s['total_tokens']:,}",
            f"  Total Cost:         ${s['total_cost_usd']:.4f}",
            f"  Total Duration:     {s['total_duration_ms']:,}ms ({s['total_duration_ms']/1000:.1f}s)",
            "",
            "BY PHASE:",
            "  Generation:",
            f"    API Calls:        {gen.get('api_calls', 0):,}",
            f"    Input Tokens:     {gen.get('input_tokens', 0):,}",
            f"    Output Tokens:    {gen.get('output_tokens', 0):,}",
            f"    Total Tokens:     {gen.get('total_tokens', 0):,}",
            f"    Cost:             ${gen.get('cost_usd', 0):.4f}",
            f"    Duration:         {gen.get('duration_ms', 0):,}ms",
            "",
            "  Validation:",
            f"    API Calls:        {val.get('api_calls', 0):,}",
            f"    Input Tokens:     {val.get('input_tokens', 0):,}",
            f"    Output Tokens:    {val.get('output_tokens', 0):,}",
            f"    Total Tokens:     {val.get('total_tokens', 0):,}",
            f"    Cost:             ${val.get('cost_usd', 0):.4f}",
            f"    Duration:         {val.get('duration_ms', 0):,}ms",
            "",
            "CACHE STATS:",
            f"  Cache Read:         {cache['total_cache_read']:,} tokens",
            f"  Cache Write:        {cache['total_cache_write']:,} tokens",
            f"  Cache Hit Rate:     {cache['cache_hit_rate']:.2%}",
            "",
            "TIMING:",
            f"  Start Time:         {timing.get('start_time', 'N/A')}",
            f"  End Time:           {timing.get('end_time', 'N/A')}",
            f"  Wall Clock:         {wall_clock:.1f}s",
            "",
            "API CALL HISTORY:",
        ]
        for call in self.usage["api_call_history"]:
            lines.append(
                f"  #{call['call_number']} [{call['phase']}] "
                f"in:{call['input_tokens']:,} out:{call['output_tokens']:,} "
                f"${call['cost_usd']:.4f} {call['duration_ms']}ms"
            )
        lines.append("")
        lines.append("=" * 60)
        return "\n".join(lines)
