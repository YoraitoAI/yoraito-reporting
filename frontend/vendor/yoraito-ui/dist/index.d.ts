import { JSX as JSX_2 } from 'react';
import { ReactNode } from 'react';

export declare function AppShell({ title, nav, actions, children }: AppShellProps): JSX_2.Element;

export declare interface AppShellProps {
    title: string;
    nav: NavItem[];
    actions?: ReactNode;
    children: ReactNode;
}

export declare function BarChart({ data, height, title, format }: ChartProps): JSX_2.Element;

export declare function Calendar({ month, selected, events, onSelect, weekend }: CalendarProps): JSX_2.Element;

export declare interface CalendarProps {
    month: string;
    selected?: string;
    events?: Record<string, string>;
    onSelect?: (iso: string) => void;
    weekend?: number[];
}

export declare interface ChartProps {
    data: Point[];
    height?: number;
    title?: string;
    format?: (value: number) => string;
}

export declare interface ChatMessage {
    id?: string;
    role: ChatRole;
    content: string;
    toolCalls?: ChatToolCall[];
    at?: string;
}

export declare function ChatPanel({ messages, onSend, busy, disabled, title, placeholder, }: ChatPanelProps): JSX_2.Element;

declare interface ChatPanelProps {
    messages: ChatMessage[];
    onSend: (text: string) => void;
    busy?: boolean;
    disabled?: boolean;
    title?: string;
    placeholder?: string;
}

export declare type ChatRole = "system" | "user" | "assistant" | "tool";

export declare interface ChatToolCall {
    id?: string;
    name: string;
    arguments?: Record<string, unknown>;
    status?: "running" | "ok" | "error";
}

export declare interface Column<T> {
    key: keyof T & string;
    header: string;
    numeric?: boolean;
}

export declare function DataGrid<T extends Record<string, unknown>>({ rows, columns, pageSize, onRowClick, empty, }: DataGridProps<T>): JSX_2.Element;

export declare interface DataGridProps<T> {
    rows: T[];
    columns: Column<T>[];
    pageSize?: number;
    onRowClick?: (row: T) => void;
    empty?: string;
}

export declare interface EvidenceFile {
    name: string;
    sha256: string;
    bytes: number;
}

export declare interface EvidenceLink {
    from: string;
    to: string;
    relation: string;
}

export declare interface EvidenceManifest {
    tool: string;
    version?: string;
    createdAt?: string;
    files: EvidenceFile[];
    chain?: number;
    links?: EvidenceLink[];
    signed?: boolean;
}

export declare function EvidencePanel({ manifest, verification, title }: EvidencePanelProps): JSX_2.Element;

declare interface EvidencePanelProps {
    manifest: EvidenceManifest;
    verification?: EvidenceVerification;
    title?: string;
}

export declare interface EvidenceVerification {
    ok: boolean;
    errors?: string[];
    files?: number;
    chain?: number;
}

export declare function FileDrop({ onFiles, accept, multiple, label, disabled }: FileDropProps): JSX_2.Element;

export declare interface FileDropProps {
    onFiles: (files: File[]) => void;
    accept?: string;
    multiple?: boolean;
    label?: string;
    disabled?: boolean;
}

export declare function LineChart({ data, height, title, format }: ChartProps): JSX_2.Element;

export declare interface NavItem {
    label: string;
    href: string;
    active?: boolean;
}

export declare interface Point {
    label: string;
    value: number;
}

export declare type ReviewAction = "approved" | "rejected" | "queried";

export declare interface ReviewItem {
    id: string;
    title: string;
    detail?: string;
    status?: "pending" | ReviewAction;
}

export declare function ReviewPanel({ items, onDecision, onSignOff, signed, title }: ReviewPanelProps): JSX_2.Element;

declare interface ReviewPanelProps {
    items: ReviewItem[];
    onDecision: (id: string, action: ReviewAction, comment: string) => void;
    onSignOff?: () => void;
    signed?: boolean;
    title?: string;
}

export { }
