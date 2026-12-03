import {
  BarChart3,
  BrainCircuit,
  Compass,
  MessageSquare,
  Search,
  Sprout,
  Tags,
  Target,
  TrendingUp,
} from "lucide-react";

export const PAGES = [
  { id: 1, key: "corpus", path: "/corpus", phase: 1, icon: BarChart3 },
  { id: 2, key: "embeddings", path: "/embeddings", phase: 2, icon: Compass },
  { id: 3, key: "lm", path: "/language-models", phase: 2, icon: BrainCircuit },
  { id: 4, key: "ner", path: "/ner", phase: 2, icon: Tags },
  { id: 5, key: "intent", path: "/intent", phase: 2, icon: Target },
  { id: 6, key: "retrieval", path: "/retrieval", phase: 2, icon: Search },
  { id: 7, key: "chat", path: "/chat", phase: 2, icon: MessageSquare },
  { id: 8, key: "services", path: "/services", phase: 2, icon: Sprout },
  { id: 9, key: "evaluation", path: "/evaluation", phase: 2, icon: TrendingUp },
];

export const getPage = (key) => PAGES.find((page) => page.key === key);
export const getPageByPath = (pathname) =>
  PAGES.find((page) => pathname === page.path || pathname.startsWith(`${page.path}/`)) ?? PAGES[0];
