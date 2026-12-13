import { Composition } from "remotion";
import { FinancialCards } from "./FinancialCards";
import { DouyinMotion } from "./DouyinMotion";
import cardsData from "../public/cards.json";
import douyinData from "../public/douyin.json";

export const RemotionRoot = () => {
  const { cards, totalDuration, totalFrames: fromJson, height: vizHeight } = cardsData;
  const totalFrames = fromJson || (cards[cards.length - 1]?.endFrame ?? 0) + 10 || 900;

  const douyinTotalFrames = douyinData.totalFrames || 900;

  return (
    <>
      <Composition
        id="FinancialCards"
        component={FinancialCards}
        durationInFrames={totalFrames}
        fps={30}
        width={1080}
        height={vizHeight || 480}
        defaultProps={{ cards, totalDuration }}
      />
      <Composition
        id="DouyinMotion"
        component={DouyinMotion}
        durationInFrames={douyinTotalFrames}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ hook: douyinData.hook, segments: douyinData.segments }}
      />
    </>
  );
};
