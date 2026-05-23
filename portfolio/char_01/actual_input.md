calm_v1:
- text: "잠깐만! 지금 그거… 진짜 위험할 수도 있어. 다시 생각해 보자......"
- speed: 1.0
- steps: 64
- cfg: 4

neutral_v2:
- text: "오늘 점심 뭐 먹지?! 매점에 새 메뉴 나왔다는데..."
- speed: 1.5
- steps: 64
- cfg: 4
- note: 새로운 메뉴 상상에 살짝 흥분, 따라서 말하기 속도 빠르게.

calm_v2:
- text: "...괜찮아... 천천히 말해도 돼. 듣고 있을게..."
- speed: 1.0
- steps: 64
- cfg: 2.5

happy_v1:
- text: "와아~ 진짜?! 나 평생 못 잊을 거야! 너무 좋아!"
- speed: 1.1
- steps: 64
- cfg: 4.0
- note: 느낌표가 음성 톤을 높임(흥분,강조,크게말함). 캐릭터 특성상 이미 톤이 높은데 더 높아지려고하니 특히 높아지는 부분은 기계적으로 주파수가 갈라짐.

happy_v2:
- text: "와아아~ 봤어 봤어? 방금 그거! 진짜 멋졌어!"
- speed: 1.1
- steps: 64
- cfg: 4.0
- note: happy_v1과 동일한 문제.

angry_v1:
- text: "[dissatisfaction-hnn] 장난해? 나 진짜 화났단 말이야. 사과 안 하면 안 봐줘!"
- speed: 1.0
- steps: 64
- cfg: 2.5
- instruct: very low pitch
- note: 높은 음성에서 주파수 갈라짐 현상이 심각해서 instruct 추가하는 실험함. 청각적으로 identity 유지하면서 톤이 조금 낮아짐. 정량검증필요.



angry_v2:
- text: "[question-en] 그건 너무하잖아... 어떻게 그래..."
- speed: 1.0
- steps: 64
- cfg: 4.0
- instruct: very low pitch
- note: angry_v2와 동일 문제. 하지만 instruct로도 해결되지 않아 대사 수정. 느낌표가 피치를 너무 올려서 사용불가 퀄리티 주범(이 음성 페르소나 베이스가 애초에 너무 높음. 이런 문제 char_02에는 없었음)



