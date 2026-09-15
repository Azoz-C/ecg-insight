import type { Mode, Recording, Region } from '@/types/ecg';
export type WorkspaceState = {
  recording: Recording | null;
  viewport: Region;
  selection: Region | null;
  beatIndex: number | null;
  mode: Mode;
  tab: string;
};
export type WorkspaceAction =
  | { type: 'load'; recording: Recording }
  | { type: 'update'; recording: Recording }
  | { type: 'viewport'; region: Region }
  | { type: 'select'; region: Region | null }
  | { type: 'beat'; index: number }
  | { type: 'mode'; mode: Mode }
  | { type: 'tab'; tab: string };
export const initialWorkspace: WorkspaceState = {
  recording: null,
  viewport: { start: 0, end: 10 },
  selection: null,
  beatIndex: null,
  mode: 'Filtered',
  tab: 'Overview',
};
export function workspaceReducer(
  state: WorkspaceState,
  action: WorkspaceAction,
): WorkspaceState {
  switch (action.type) {
    case 'load':
      return {
        ...initialWorkspace,
        recording: action.recording,
        viewport: {
          start: 0,
          end: Math.min(10, action.recording.analysis.summary.duration),
        },
        selection: action.recording.regions.selected || null,
      };
    case 'update':
      return {
        ...state,
        recording: action.recording,
        beatIndex:
          state.recording?.analysis.revision ===
          action.recording.analysis.revision
            ? state.beatIndex
            : null,
      };
    case 'viewport':
      return { ...state, viewport: action.region };
    case 'select':
      return { ...state, selection: action.region, beatIndex: null };
    case 'beat':
      return { ...state, beatIndex: action.index, tab: 'Beats' };
    case 'mode':
      return { ...state, mode: action.mode };
    case 'tab':
      return { ...state, tab: action.tab };
  }
}
