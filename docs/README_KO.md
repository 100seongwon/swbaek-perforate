# Swbaek Perforate 사용법

[English README](../README.md)

메인은 **블렌더 지오메트리 노드로 타공·음각·양각 패턴을 만드는 에셋**입니다. 설계 데이터가 필요할 때만 별도의 **NURBS Proto용 브리지**로 같은 패턴을 CAD 바디에 적용할 수 있습니다. NURBS Proto 공식 애드온이 아닌 독립 연동 도구입니다. 지오노드 1.0.5와 변환 애드온 1.1.5는 별개입니다.

## 1. 지오노드만 쓰기

- [지오노드 예제 .blend](../assets/Swbaek_Perforate_Geometry_Nodes_1.0.5.blend)를 열거나, 내 파일에서 **File → Append → NodeTree → Swbaek Perforate 1.0.5**를 가져옵니다.
- 메시 오브젝트에 Geometry Nodes 모디파이어를 추가한 뒤 그룹을 선택합니다.
- **Operation**은 관통·음각·양각, **Shape**는 도형, **Pitch**는 구멍 사이 간격입니다. **Region | local XY**에서 적용 범위와 위치를 조절합니다. **Preview Only**로 켜두면 절삭 없이 패턴을 확인할 수 있습니다.
- 표면을 따라 돌리려면 **Direction → Surface Normal**, 지정 면에서만 쓰려면 **Limit to Selection**을 사용합니다. 그라데이션은 반대로 돌릴 수 있으며, 음각 깊이·양각 높이에도 따로 적용할 수 있습니다.

## 2. 실제 CAD·STEP으로 넘기기

1. Blender 5.3 Windows에서 [NURBS Proto 0.16.0](https://github.com/cekuhnen/blender-nurbs/releases/tag/v0.16.0)을 켭니다.
2. **Preferences → Get Extensions → Install from Disk**로 브리지 ZIP을 설치합니다.
3. [CAD 예제](../examples/Perforate_CAD_Demo.blend)를 열거나, **닫힌 NURBS Proto 솔리드**에 지오노드를 붙입니다. 열린 서페이스와 일반 메시는 CAD 변환 대상이 아닙니다.
4. 오브젝트 선택 → **N → Perforate Bridge → Convert to NURBS**. 기존 설정을 읽어 원본과 별개인 CAD 결과를 만듭니다. 500개를 넘으면 확인하고 진행합니다.
5. 결과를 선택한 채 NURBS Proto의 STEP 내보내기를 사용합니다. 수정은 **Back to Geometry Nodes**, 화면의 음영이나 면만 정리할 땐 **Refine Viewport**입니다. 다시 변환하면 기존에 연결된 결과가 교체되므로 보관할 버전은 먼저 STEP으로 내보내세요.

지원 도형은 원·타원·슬롯·사각·육각·삼각입니다. **Custom Cutter는 기존 지오노드의 메시 모드에서만 지원**합니다. 원형의 Hole Sides 값은 화면에서 원을 몇 조각으로 보여줄지 정하는 값이며, CAD로 옮길 때는 원통면으로 다시 만듭니다.

예제의 원형 관통과 사각 음각은 STEP으로도 동봉했습니다. 실제 소요 시간은 구멍 수, 형상 및 배치에 따라 달라집니다.

