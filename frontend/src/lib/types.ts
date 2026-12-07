export type BlockType =
  | "song"
  | "reading"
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
  isBlank: boolean;
  /** UI-only: true when user has confirmed the selection */
  closed?: boolean;
  /** UI-only: catalog-song lyrics were edited for this service (emit paragraphs). */
  lyricsEdited?: boolean;
}

export interface ReadingBlock extends BlockBase {
  type: "reading";
  reference: string;
  /** UI-only: true when user has confirmed the input */
  closed?: boolean;
}

export interface TextBlock extends BlockBase {
  type: "text";
  subtitle?: string;
  title?: string;
  body: string;
  /** UI-only: true when user has confirmed the text */
  closed?: boolean;
}

export interface SupperBlock extends BlockBase {
  type: "supper";
  notes?: string;
  /** UI-only: true when user has confirmed the supper block */
  closed?: boolean;
}

export type Block =
  | SongBlock
  | ReadingBlock
  | TextBlock
  | SupperBlock;

export interface FormState {
  title: string;
  program: Block[];
}

export interface SongCatalogEntry {
  id: number | string;
  /** user-readable title in Portuguese */
  title: string;
}

export interface TextCatalogEntry {
  id: string;
  /** user-readable title in Portuguese */
  title: string;
  subtitle?: string;
}
