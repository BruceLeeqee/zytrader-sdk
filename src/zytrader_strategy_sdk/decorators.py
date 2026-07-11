"""
@strategy 装饰器，用于将策略定义为简单的函数或类。

用法：
    @strategy(name="MA 金叉", period="1d")
    class MACrossover:
        async def on_start(self, ctx): ...
        async def on_bar(self, ctx, snapshot): ...

    @strategy(name="动量轮动")
    async def momentum(ctx, snapshot):
        # 基于函数的策略
        ...
"""

from __future__ import annotations

import functools
import inspect
from typing import Any, Callable, TypeVar

T = TypeVar("T", bound=type)


def strategy(
    name: str = "",
    period: str = "1d",
    description: str = "",
    version: str = "0.1.0",
    author: str = "",
) -> Callable[[T], T]:
    """
    将类或函数标记为 ZyTrader 策略的装饰器。

    应用于类时，添加引擎用于注册和发现的元数据属性。

    应用于异步函数时，将其包装在最小化的 StrategyProtocol 适配器中——
    该函数会在每个 bar 被调用。
    """

    def decorator(target: T) -> T:
        if inspect.isclass(target):
            # 基于类的策略：附加元数据
            target._zytrader_strategy = True  # type: ignore[attr-defined]
            target._strategy_name = name or target.__name__  # type: ignore[attr-defined]
            target._strategy_period = period  # type: ignore[attr-defined]
            target._strategy_description = description  # type: ignore[attr-defined]
            target._strategy_version = version  # type: ignore[attr-defined]
            target._strategy_author = author  # type: ignore[attr-defined]

            # 如果装饰器中未提供名称，则将其作为属性暴露
            if not hasattr(target, 'name'):
                target.name = property(lambda self: self._strategy_name)  # type: ignore[attr-defined]

            return target

        elif inspect.iscoroutinefunction(target) or callable(target):
            # 基于函数的策略：包装在简单的适配器类中
            func = target

            @functools.wraps(func)
            class FunctionStrategyAdapter:
                """自动生成的适配器，将函数包装为策略。"""
                _zytrader_strategy = True
                _strategy_name = name or func.__name__
                _strategy_period = period
                _strategy_description = description
                _strategy_version = version
                _strategy_author = author

                @property
                def name(self) -> str:
                    return self._strategy_name

                @property
                def wants_vectorized(self) -> bool:
                    return False

                @property
                def required_factors(self) -> list[str]:
                    return []

                async def on_start(self, ctx: Any) -> None:
                    pass

                async def on_selection(self, ctx: Any) -> None:
                    pass

                async def on_bar(self, ctx: Any, snapshot: Any) -> None:
                    return await func(ctx, snapshot)

                async def on_stop(self, ctx: Any) -> None:
                    pass

            return FunctionStrategyAdapter  # type: ignore[return-value]

        else:
            raise TypeError(
                f"@strategy 只能装饰类或异步函数，"
                f"收到类型 {type(target).__name__}"
            )

    return decorator


def is_strategy(obj: Any) -> bool:
    """检查对象是否为 ZyTrader 策略（是否具有 _zytrader_strategy 标记）。"""
    return getattr(obj, '_zytrader_strategy', False)
