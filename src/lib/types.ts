export type BlockType =
  | "song"
  | "reading"
  | "title"
  | "text"
  | "supper";

export interface BlockBase {
  id: string;
  type: BlockType;
}

export interface SongBlock extends BlockBase {
  type: "song";
  /** catalog id, or null for a blank song */
  songId: number | string | null;
  /** blank-song title (content in Portuguese) */
  customTitle?: string;
  /** blank-song lyrics: one list item per paragraph */
  paragraphs?: string[];
  isKids: boolean;
  isBlank: boolean;
}

export interface ReadingBlock extends BlockBase {
  type: "reading";
  reference: string;
}

export interface TitleBlock extends BlockBase {
  type: "title";
  title: string;
  subtitle?: string;
}

export interface TextBlock extends BlockBase {
  type: "text";
  title?: string;
  body: string;
}

export interface SupperBlock extends BlockBase {
  type: "supper";
  notes?: string;
}

export type Block =
  | SongBlock
  | ReadingBlock
  | TitleBlock
  | TextBlock
  | SupperBlock;

export interface FormState {
  title: string;
  supper: boolean;
  program: Block[];
}

export interface SongCatalogEntry {
  id: number | string;
  /** user-readable title in Portuguese */
  title: string;
}
