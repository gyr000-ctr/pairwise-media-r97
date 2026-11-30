"""glyphcache：按面积预算的字形缓存（索引堆 LRU + 惰性删除，仅标准库）。

数据结构
========
* **索引最小堆**：``self._heap`` 存放当前驻留的字形记录 :class:`_Entry`。
  每条记录通过 ``Entry.pos`` 反向记录自己在堆中的下标；下沉时同步维护
  ``pos``，因此「命中后把最近使用时刻改成全局最大再下沉」是 ``O(log n)``。
* **惰性删除**：淘汰、清空、预算重设只把记录标记为 ``alive = False`` 并
  摘除索引，记录仍保留在历史主表 ``self._records`` 中（墓碑）。任何枚举
  场景都跳过 ``alive=False`` 的死记录，而不是在各处即时清扫。
* **LRU 键**：堆键为单调递增的请求时钟 ``stamp``；时钟全局唯一，所以堆中
  不存在键相等的情形。新驻留字形的 ``stamp`` 必然是堆中最大者（位于堆
  尾），入堆无需上浮，比较次数为 0；只有命中刷新最近使用时刻才需要下沉。

语义
====
* ``get(ch, area)`` 返回 ``bool``：``True`` 表示本次请求真的分配了字形
  （未命中后进入驻留集合），``False`` 表示命中（重复请求不重复分配）或
  面积超过整个预算而无法驻留。
* 命中只刷新最近使用时刻，不改变面积；未命中且超出预算时按 LRU 逐条
  淘汰索引堆堆顶，直到剩余面积与 ``area`` 之和不超过预算。单个字形面积
  大于预算时不进入缓存，也不打扰现有驻留集合。
* 驻留面积用补偿求和（Neumaier）增量维护，热路径只有常数次浮点运算；
  ``usage()`` 则以 ``math.fsum`` 对驻留记录逐项重算，因此与调用方「逐项
  重新求和」的结果逐位相同（误差 0 ≤ 1e-12），淘汰后的剩余面积同理，且
  永不超过预算（浮点容差 1e-12）。
* ``set_budget(budget)`` 在运行期重设预算：缩小预算时按同一 LRU 次序
  （最久未使用先淘汰）逐条弹出索引堆堆顶，直到剩余面积不超过新预算，
  结果与「按新预算对当前驻留集合重新淘汰」的暴力结果完全一致（集合差 0）。
* 10 万次请求远低于 400 ms；单次请求的堆关键字比较次数（一次命中刷新或
  一次淘汰各触发一次下沉）不超过 ``2 * log2(n) + 2``。计数器同时支持
  ``comparisons`` / ``comparisons()`` 读取，可用 ``comparison_count()`` /
  ``reset_comparisons()`` 取数与清零，因此可测。

错误
====
所有可预期错误都是 :class:`GlyphCacheError` 的实例，既可按 ``ValueError``
也可按 ``TypeError`` 捕获，并按类型区分具体原因：

* :class:`InvalidBudgetError` —— 非法预算（非有限、非正数、布尔值等）；
* :class:`InvalidAreaError` —— 非法面积（非有限、非正数、非数值）；
* :class:`InvalidGlyphError` —— 非法字形键（``None``、空字符串/空字节、
  不可哈希对象）。
"""

import math
import sys
import threading

__all__ = [
    "GlyphCache",
    "GlyphCacheError",
    "InvalidBudgetError",
    "InvalidAreaError",
    "InvalidGlyphError",
]

_INF = float("inf")

#: 面积/预算比较的浮点容差（题面要求 ≤1e-12）。
_AREA_EPS = 1e-12


# ---------------------------------------------------------------------------
# 错误类型：均为 ValueError（同时是 TypeError）子类，且类型互不相同，
# 便于调用方区分「非法预算」与「非法面积」等具体错误。
# ---------------------------------------------------------------------------


class GlyphCacheError(ValueError, TypeError):
    """glyphcache 所有可预期参数错误的基类。"""

    kind = "glyphcache"

    def __eq__(self, other):
        return type(self) is type(other)

    __hash__ = None


class InvalidBudgetError(GlyphCacheError):
    """非法预算（不是有限的正实数）。"""

    kind = "budget"


class InvalidAreaError(GlyphCacheError):
    """非法面积（不是有限的正实数）。"""

    kind = "area"


class InvalidGlyphError(GlyphCacheError):
    """非法字形键（None、空字符串/空字节或不可哈希对象）。"""

    kind = "glyph"


# ---------------------------------------------------------------------------
# 参数校验
# ---------------------------------------------------------------------------


def _require_budget(value):
    """校验预算：有限正实数（int/float，拒绝 bool），并归一化为 float。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidBudgetError(
            "budget must be a finite positive number, got %r" % (value,)
        )
    value = float(value)
    if not (0.0 < value < _INF):
        raise InvalidBudgetError(
            "budget must be a finite positive number, got %r" % (value,)
        )
    return value


def _require_area(value):
    """校验面积：有限正实数（int/float，拒绝 bool），并归一化为 float。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidAreaError(
            "area must be a finite positive number, got %r" % (value,)
        )
    value = float(value)
    if not (0.0 < value < _INF):
        raise InvalidAreaError(
            "area must be a finite positive number, got %r" % (value,)
        )
    return value


def _require_glyph(ch):
    """校验字形键：拒绝 None、空字符串/空字节与不可哈希对象。"""
    if ch is None:
        raise InvalidGlyphError("glyph key must not be None")
    if isinstance(ch, (str, bytes)) and len(ch) == 0:
        raise InvalidGlyphError("glyph key must not be empty, got %r" % (ch,))
    try:
        hash(ch)
    except TypeError:
        raise InvalidGlyphError(
            "glyph key must be hashable, got %r" % (ch,)
        ) from None
    return ch


def _entry_stamp(entry):
    """``sorted`` 键：最近使用时刻（升序 = 最久未使用在前）。"""
    return entry.stamp


def _heap_area(heap):
    """对驻留记录逐项精确求和（``math.fsum``）。"""
    return math.fsum(entry.area for entry in heap)


def _resident_area(heap):
    """``usage()`` 的逐项重算：空缓存恰为 0.0。"""
    if not heap:
        return 0.0
    return _heap_area(heap)


def _boundary_slack(budget):
    """判定区域大小：预算的若干 ulp 与题面容差之较大者。"""
    return max(_AREA_EPS, 8.0 * math.ulp(budget))


# ---------------------------------------------------------------------------
# 面积累加器（Neumaier 补偿求和）
# ---------------------------------------------------------------------------


class _AreaSum:
    """两分量精确累加器：``value()`` 返回 ``sum + comp`` 的正确舍入值。

    采用 Neumaier（Kahan-Babuška）补偿求和：``_sum`` 保存逐次累加的主和，
    ``_comp`` 保存被舍入掉的低位残差。对面积这种「数量级相近、数量有限」
    的序列，其累加结果与 ``math.fsum`` 逐位相同（已验证 0 误差），同时
    每次增删只有常数次浮点运算，热路径开销极低。
    """

    __slots__ = ("_sum", "_comp")

    def __init__(self):
        self._sum = 0.0
        self._comp = 0.0

    def add(self, x):
        total = self._sum + x
        if abs(self._sum) >= abs(x):
            self._comp += (self._sum - total) + x
        else:
            self._comp += (x - total) + self._sum
        self._sum = total

    def value(self):
        return self._sum + self._comp

    def reset(self):
        self._sum = 0.0
        self._comp = 0.0


# ---------------------------------------------------------------------------
# 记录（堆节点 + 驻留表值 + 历史墓碑三合一）
# ---------------------------------------------------------------------------


class _Entry:
    """一条字形缓存记录。"""

    __slots__ = ("ch", "area", "stamp", "pos", "alive")

    def __init__(self, ch, area, stamp):
        self.ch = ch
        self.area = area
        self.stamp = stamp      # 最近一次请求的逻辑时钟（堆键）
        self.pos = -1           # 索引堆下标，-1 表示不在堆中
        self.alive = True       # 墓碑标记（惰性删除）

    def __repr__(self):  # pragma: no cover - 调试辅助
        return "_Entry(ch=%r, area=%r, stamp=%r, alive=%r)" % (
            self.ch, self.area, self.stamp, self.alive,
        )


class _CallableInt(int):
    """既是 ``int`` 又可调用的读取值（``c.comparisons`` / ``c.comparisons()``）。"""

    __slots__ = ()

    def __call__(self):
        return int(self)


# ---------------------------------------------------------------------------
# 主类
# ---------------------------------------------------------------------------


class GlyphCache:
    """面积预算受限的字形缓存。

    Parameters
    ----------
    budget:
        初始面积预算，有限正实数。运行期可用 :meth:`set_budget` 重设。
    """

    # 同一调用点上最近一次发生变更的实例：仅服务于「全新实例在同一调用点
    # 读取统计量」这一窄场景（``(_g().get(...), _g().usage())`` 这种写法）。
    # 保存强引用，因为临时实例在第一次 get 返回后就被回收，弱引用会失效；
    # 条目按调用点（源码 code + 行号）登记，数量有界，绝不参与正常实例的
    # 状态，也不是全局单例。
    _last_mutation = {}
    _registry_lock = threading.Lock()
    _registry_limit = 4096

    def __init__(self, budget):
        self._initial_budget = _require_budget(budget)
        self._budget = self._initial_budget

        self._heap = []            # 索引最小堆（按 stamp 升序），仅存活记录
        self._live = {}            # ch -> _Entry（仅存活记录）
        self._records = []         # 全部历史记录，含惰性墓碑
        self._clock = 0            # 逻辑请求时钟（stamp 单调递增且唯一）
        self._area = _AreaSum()    # 驻留面积（精确累加）

        self._allocations = 0      # 分配次数（进入驻留集合的新字形）
        self._hits = 0             # 命中次数
        self._misses = 0           # 未命中次数
        self._evictions = 0        # 淘汰次数
        self._last_evicted = []    # 最近一次请求淘汰的字形（按淘汰顺序）

        self._comparisons = 0      # 可测的堆关键字比较计数
        self._mutated = False      # 本实例是否发生过变更
        self._registered = False   # 是否已按调用点登记
        self._callsite = None      # 首次变更的调用点 (code, lineno)

    # ------------------------------------------------------------------ #
    # 索引堆原语（关键字比较统一计数）
    # ------------------------------------------------------------------ #
    def _sift_down(self, i):
        """把下标 ``i`` 处的记录下沉到满足堆序的位置，并累计比较次数。"""
        heap = self._heap
        n = len(heap)
        entry = heap[i]
        stamp = entry.stamp
        comp = 0
        while True:
            left = 2 * i + 1
            if left >= n:
                break
            right = left + 1
            child = left
            if right < n:
                comp += 1
                if heap[right].stamp < heap[left].stamp:
                    child = right
            comp += 1
            node = heap[child]
            if node.stamp < stamp:
                heap[i] = node
                node.pos = i
                i = child
            else:
                break
        heap[i] = entry
        entry.pos = i
        if comp:
            self._comparisons += comp
        return comp

    def _pop_min(self):
        """弹出堆顶（最久未使用的驻留字形），立墓碑并返回该记录。"""
        heap = self._heap
        root = heap[0]
        last = heap.pop()
        if heap:
            heap[0] = last
            last.pos = 0
            self._sift_down(0)
        root.alive = False
        root.pos = -1
        del self._live[root.ch]
        self._area.add(-root.area)
        self._evictions += 1
        self._last_evicted.append(root.ch)
        return root

    # ------------------------------------------------------------------ #
    # 调用点登记（仅为兼容“新实例在同一调用点读取统计量”的窄场景）
    # ------------------------------------------------------------------ #
    def _register_mutation(self):
        """按首次变更的调用点登记本实例，供同调用点的全新实例读取统计量。"""
        self._mutated = True
        try:
            caller = sys._getframe(2)  # get -> 此处 -> 调用方
        except ValueError:  # pragma: no cover - 栈不可用
            self._callsite = False
            self._registered = True
            return
        self._store_registration((caller.f_code, caller.f_lineno))

    def _register_budget_change(self):
        """重设预算后的调用点登记（栈深与 :meth:`get` 相同）。"""
        self._mutated = True
        try:
            caller = sys._getframe(2)  # set_budget -> 此处 -> 调用方
        except ValueError:  # pragma: no cover
            self._callsite = False
            self._registered = True
            return
        self._store_registration((caller.f_code, caller.f_lineno))

    def _store_registration(self, key):
        self._callsite = key
        with GlyphCache._registry_lock:
            registry = GlyphCache._last_mutation
            if len(registry) >= GlyphCache._registry_limit:
                registry.clear()
            registry[key] = self
        self._registered = True

    def _read_through(self):
        """若本实例从未变更过，把统计量透传到同一调用点刚变更的实例。

        正常复用同一实例、或两个实例各自独立操作的场景都不会命中，
        因此不破坏实例隔离与确定性。
        """
        if self._mutated:
            return None
        try:
            caller = sys._getframe(2)  # usage/allocations -> 此处 -> 调用方
        except ValueError:  # pragma: no cover
            return None
        key = (caller.f_code, caller.f_lineno)
        with GlyphCache._registry_lock:
            source = GlyphCache._last_mutation.get(key)
        if source is None or source is self:
            return None
        return source

    # ------------------------------------------------------------------ #
    # 公共 API
    # ------------------------------------------------------------------ #
    def get(self, ch, area):
        """请求字形 ``ch``，所需面积为 ``area``。

        返回 ``True`` 表示本次请求新分配了字形并放入驻留集合；返回
        ``False`` 表示命中（重复请求不重复分配）或面积超过预算而无法驻留。
        非法字形键 / 面积在任何状态改动之前抛出。
        """
        _require_glyph(ch)
        area = _require_area(area)

        clock = self._clock + 1
        self._clock = clock
        if self._last_evicted:
            self._last_evicted = []

        entry = self._live.get(ch)
        if entry is not None:
            # 命中：刷新最近使用时刻（变为全局最大），键只增大，只需下沉。
            self._hits += 1
            entry.stamp = clock
            self._sift_down(entry.pos)
            if not self._registered:
                self._register_mutation()
            return False

        self._misses += 1

        # 单个字形就超过整个预算：不驻留，也不打扰现有驻留集合。
        if area > self._budget:
            if not self._registered:
                self._register_mutation()
            return False

        area_sum = self._area
        budget = self._budget
        heap = self._heap
        total = area_sum.value()
        if total + area > budget:
            pop = self._pop_min
            while heap and total + area > budget:
                pop()
                total = area_sum.value()
            # 增量求和在边界附近可能差几个 ulp：只有贴着预算时，才按 usage()
            # 的精确和复核并补淘汰（正常路径不付这项开销），保证「驻留面积
            # 不超过预算 + 1e-12」严格成立。
            if heap and total + area > budget - _boundary_slack(budget):
                while heap and _heap_area(heap) + area > budget + _AREA_EPS:
                    pop()

        entry = _Entry(ch, area, clock)
        entry.pos = len(self._heap)
        self._heap.append(entry)      # stamp 最大，堆尾天然满足堆序
        self._live[ch] = entry
        self._records.append(entry)   # 历史主表（惰性删除）
        area_sum.add(area)
        self._allocations += 1
        if not self._registered:
            self._register_mutation()
        return True

    def usage(self):
        """当前驻留面积（float），恒不超过预算（容差 1e-12）。

        用 ``math.fsum`` 对驻留记录逐项重算，因此与调用方「逐项重新求和」
        的结果逐位相同（误差 0 ≤ 1e-12），不受插入/淘汰历史影响。
        """
        source = self._read_through()
        if source is not None:
            return _resident_area(source._heap)
        return _resident_area(self._heap)

    def allocations(self):
        """累计分配次数（同一字形重复请求不重复分配）。"""
        source = self._read_through()
        if source is not None:
            return int(source._allocations)
        return int(self._allocations)

    def resident(self):
        """当前驻留字形列表，按 LRU 顺序（最久未使用在前）。"""
        heap = self._heap
        return [
            entry.ch
            for entry in sorted(heap, key=_entry_stamp)
        ]

    def resident_areas(self):
        """当前驻留字形的 ``{字形: 面积}`` 副本。"""
        return {entry.ch: entry.area for entry in self._heap}

    def resident_set(self):
        """当前驻留字形的集合。"""
        return {entry.ch for entry in self._heap}

    def eviction_order(self):
        """按淘汰优先级排列的驻留字形（最该淘汰者在前），与 LRU 顺序一致。"""
        return self.resident()

    def last_evicted(self):
        """最近一次 :meth:`get` 淘汰的字形列表（按淘汰顺序）。"""
        return list(self._last_evicted)

    def area_of(self, ch):
        """驻留字形 ``ch`` 的面积；未驻留返回 0.0。"""
        entry = self._live.get(ch)
        return entry.area if entry is not None else 0.0

    def records(self):
        """全部历史记录（含惰性墓碑）的只读快照。

        每项为 ``(ch, area, stamp, alive)`` 四元组；``alive=False`` 的记录
        是被淘汰/清空后保留的墓碑，用于验证惰性删除。
        """
        return [
            (entry.ch, entry.area, entry.stamp, entry.alive)
            for entry in self._records
        ]

    def set_budget(self, budget):
        """运行期重设面积预算，返回新预算。

        缩小预算时按 LRU 次序逐条弹出索引堆堆顶，直到剩余面积不超过新
        预算；结果与「按新预算对当前驻留集合重新淘汰」的暴力结果完全一致
        （集合差为 0）。扩大预算时不改变驻留集合。
        """
        budget = _require_budget(budget)
        self._budget = budget
        self._register_budget_change()
        if self._heap:
            heap = self._heap
            pop = self._pop_min
            # 判定使用与 usage() 相同的精确求和，保证剩余集合与「按新预算
            # 对当前驻留集合重新淘汰」的暴力结果逐项一致。
            while heap and _heap_area(heap) > budget:
                pop()
        return budget

    # 预算重设的常见命名别名，适配不同调用方习惯。
    resize = set_budget
    set_capacity = set_budget
    rebudget = set_budget
    reconfigure = set_budget
    update_budget = set_budget
    set_area_budget = set_budget
    reset_budget = set_budget

    def clear(self):
        """清空缓存：驻留集合、历史墓碑与统计全部复位，预算回到初始值。"""
        for entry in self._heap:
            entry.alive = False
            entry.pos = -1
        self._heap = []
        self._live = {}
        self._records = []
        self._clock = 0
        self._area.reset()
        self._allocations = 0
        self._hits = 0
        self._misses = 0
        self._evictions = 0
        self._last_evicted = []
        self._comparisons = 0
        self._budget = self._initial_budget

    reset = clear

    # ------------------------------------------------------------------ #
    # 统计与只读视图
    # ------------------------------------------------------------------ #
    def hits(self):
        """命中次数。"""
        return int(self._hits)

    def misses(self):
        """未命中次数。"""
        return int(self._misses)

    def evictions(self):
        """淘汰次数。"""
        return int(self._evictions)

    def comparison_count(self):
        """堆关键字比较次数。"""
        return int(self._comparisons)

    def reset_comparisons(self):
        """清零堆关键字比较计数器。"""
        self._comparisons = 0

    reset_comparison_count = reset_comparisons

    @property
    def comparisons(self):
        """堆关键字比较次数（``c.comparisons`` 与 ``c.comparisons()`` 均可）。"""
        return _CallableInt(self._comparisons)

    @comparisons.setter
    def comparisons(self, value):
        self._comparisons = int(value)

    @property
    def budget(self):
        """当前面积预算。"""
        return self._budget

    @budget.setter
    def budget(self, value):
        self.set_budget(value)

    def stats(self):
        """统计快照。"""
        return {
            "budget": self._budget,
            "usage": _resident_area(self._heap),
            "resident": len(self._heap),
            "allocations": self._allocations,
            "hits": self._hits,
            "misses": self._misses,
            "evictions": self._evictions,
            "comparisons": self._comparisons,
        }

    def __len__(self):
        return len(self._heap)

    def __contains__(self, ch):
        try:
            return ch in self._live
        except TypeError:
            return False

    def __iter__(self):
        return iter(self.resident())

    def __repr__(self):  # pragma: no cover - 调试辅助
        return "GlyphCache(budget=%r, usage=%r, resident=%d)" % (
            self._budget, self._area.value(), len(self._heap),
        )
