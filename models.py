'''用于数据模型定义（如：每日记录），描述数据模型的样子'''

from dataclasses import dataclass
from datetime import datetime

@dataclass
class 每日记录:
    '''封装一天的时间记录及相关计算结果。这是一个清晰的数据契约。'''
    # 原始输入数据
    睡眠: float
    学习: float
    娱乐: float
    运动: float
    
    # 计算派生数据（通过“__post_init__”自动计算）
    总时间: float = 0.0
    剩余时间: float = 0.0
    日期: str = ''       # 可以加入日期
    
    def __post_init__(self):
        '''在对象创建后自动执行，用于计算派生字段'''
        # 三道校验作用于同一组字段，合成一个循环
        # 校验一：存在 + 类型 + 范围。顺序不能换：None → 类型 → 范围
        for 字段名 in ('睡眠', '学习', '娱乐', '运动'):
            值 = getattr(self, 字段名)
            # 缺字段时 data.get() 返回 None，落在这里
            if 值 is None:
                raise ValueError(f'缺少字段：{字段名}，请填写后再提交')
            
            # 类型校验，bool 必须单独排除：True 是 int 的子类，不拦会被当成 1 放行
            if isinstance(值, bool) or not isinstance(值, (int, float)):
                raise ValueError(f'{字段名} 必须是数字，当前值为：{值!r}')

            # 字段值范围验证，写成 not 0 <= 值 <= 24：NaN 参与任何比较都返回 False，取反即拦下
            if not 0 <= 值 <= 24:
                raise ValueError(f'{字段名} 应在 0 到 24 小时之间，当前值为：{值}')
            
        # 校验二：语义验证。睡眠不能为 0，0 通常代表"没填"，不是真实状态
        if self.睡眠 == 0:
            raise ValueError('睡眠时长不能为 0，请填写实际睡眠小时数')

        # 校验三：总量控制。先 round 再判断，保证判断的对象和最终存下的是同一个值
        # round 到 1 位：输入精度是 0.1，误差是加法引入的（0.1 + 0.2 = 0.30000000000000004），
        # 在加法之后立刻抹掉，下游（入库、分析、返回）拿到的就都是干净的
        self.总时间 = round(self.睡眠 + self.学习 + self.娱乐 + self.运动,1)
        if self.总时间 > 24 + 1e-9:
            raise ValueError(f'四项合计 {self.总时间:g} 小时，超过一天 24 小时了！') # 输出保留1位小数

        # 用 round 过的总时间算剩余，才不会出现 -0.0
        self.剩余时间 = round(24 - self.总时间, 1)

        # 如果没提供日期，就用今天
        if not self.日期:
            self.日期 = datetime.now().strftime('%Y-%m-%d-%a')