# Write the benchmarking functions here.
# See "Writing benchmarks" in the asv docs for more information.
import statistics
import tracemalloc
from functools import partial


class BenchmarkStats:
    """Collect and report statistics from multiple benchmark runs."""

    def __init__(self, name, timings, mem_peaks=None):
        self.name = name
        self.timings = timings
        self.mem_peaks = mem_peaks or []

    @property
    def mean(self):
        return statistics.mean(self.timings) if self.timings else 0

    @property
    def stdev(self):
        return statistics.stdev(self.timings) if len(self.timings) > 1 else 0

    @property
    def median(self):
        return statistics.median(self.timings) if self.timings else 0

    @property
    def peak_memory(self):
        return max(self.mem_peaks) if self.mem_peaks else 0

    def format_summary(self):
        """Format a summary string using tqdm's format_sizeof for memory."""
        from tqdm import tqdm
        parts = [f"{self.name}: mean={self.mean:.4f}s"]
        if len(self.timings) > 1:
            parts.append(f"stdev={self.stdev:.4f}s")
        parts.append(f"median={self.median:.4f}s")
        if self.peak_memory > 0:
            mem_str = tqdm.format_sizeof(self.peak_memory, 'B', divisor=1024)
            parts.append(f"peak_mem={mem_str}")
        return ", ".join(parts)


class Comparison:
    """Running time of wrapped empty loops"""
    def __init__(self, length, track_memory=False, num_runs=1):
        try:
            from time import process_time
            self.time = process_time
        except ImportError:
            from time import clock
            self.time = clock
        self.iterable = range(int(length))
        self.track_memory = track_memory
        self.num_runs = max(1, num_runs)

    def run(self, cls):
        if self.track_memory:
            tracemalloc.start()
        pbar = cls(self.iterable)
        t0 = self.time()
        [0 for _ in pbar]  # pylint: disable=pointless-statement
        t1 = self.time()
        mem_peak = 0
        if self.track_memory:
            _, mem_peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
        return (t1 - t0, mem_peak) if self.track_memory else t1 - t0

    def run_stats(self, cls):
        """Run multiple times and collect statistics."""
        timings = []
        mem_peaks = []
        for _ in range(self.num_runs):
            result = self.run(cls)
            if isinstance(result, tuple):
                timings.append(result[0])
                mem_peaks.append(result[1])
            else:
                timings.append(result)
        name = getattr(cls, '__name__', str(cls))
        return BenchmarkStats(name, timings, mem_peaks)

    def run_by_name(self, method):
        return getattr(self, method.replace("-", "_"))()

    def format_result(self, elapsed, mem_bytes=None):
        """Format benchmark result with timing and optional memory info."""
        from tqdm import tqdm
        result = f"{elapsed:.4f}s"
        if mem_bytes is not None and mem_bytes > 0:
            result += f" (peak mem: {tqdm.format_sizeof(mem_bytes, 'B', divisor=1024)})"
        return result

    def no_progress(self):
        return self.run(lambda x: x)

    def tqdm_optimised(self):
        from tqdm import tqdm
        return self.run(partial(tqdm, miniters=6e5, smoothing=0))

    def tqdm(self):
        from tqdm import tqdm
        return self.run(tqdm)

    def alive_progress(self):
        from alive_progress import alive_bar

        class wrapper:
            def __init__(self, iterable):
                self.iterable = iterable

            def __iter__(self):
                iterable = self.iterable
                with alive_bar(len(iterable)) as bar:
                    for i in iterable:
                        yield i
                        bar()

        return self.run(wrapper)

    # def progressbar(self):
    #     from progressbar.progressbar import ProgressBar
    #     return self.run(ProgressBar())

    def progressbar2(self):
        from progressbar import progressbar
        return self.run(progressbar)

    def rich(self):
        from rich.progress import track
        return self.run(track)


# thorough test against no-progress
slow = Comparison(6e6)


def track_tqdm(method):
    return slow.run_by_name(method)


track_tqdm.params = ["tqdm", "tqdm-optimised", "no-progress"]
track_tqdm.param_names = ["method"]
track_tqdm.unit = "Seconds (lower is better)"

# quick test against alternatives
fast = Comparison(1e5)


def track_alternatives(library):
    return fast.run_by_name(library)


track_alternatives.params = ["rich", "progressbar2", "alive-progress", "tqdm"]
track_alternatives.param_names = ["library"]
track_alternatives.unit = "Seconds (lower is better)"


# memory-aware comparison for overhead analysis
mem_comparison = Comparison(1e5, track_memory=True)


def track_memory(method):
    """Track peak memory usage of progress bar libraries."""
    result = mem_comparison.run_by_name(method)
    if isinstance(result, tuple):
        elapsed, mem_peak = result
        return mem_peak
    return 0


track_memory.params = ["tqdm", "tqdm-optimised", "no-progress"]
track_memory.param_names = ["method"]
track_memory.unit = "Bytes (lower is better)"


# statistical comparison with multiple runs
stat_comparison = Comparison(1e4, track_memory=True, num_runs=3)


def track_tqdm_stats(method):
    """Run tqdm benchmark multiple times and return median time."""
    cls_map = {
        "tqdm": lambda: stat_comparison.tqdm,
        "tqdm-optimised": lambda: stat_comparison.tqdm_optimised,
        "no-progress": lambda: stat_comparison.no_progress,
    }
    getter = cls_map.get(method.replace("-", "_"), cls_map.get(method))
    if getter is None:
        return 0
    fn = getter()
    # return single run timing for ASV compatibility
    return fn if not isinstance(fn, tuple) else fn[0]


track_tqdm_stats.params = ["tqdm", "tqdm-optimised", "no-progress"]
track_tqdm_stats.param_names = ["method"]
track_tqdm_stats.unit = "Seconds (lower is better)"
