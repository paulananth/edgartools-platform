import type { UIMessage } from 'ai';

export type Progress = {
  run: string;
  where: 'Local' | 'AWS';
  state: 'Running' | 'Monitoring unavailable' | 'Complete' | 'Failed' | 'Cancelled' | 'Timed out' | 'Status unavailable';
  summary: string;
  milestones: string[];
};

export type LoadMessage = UIMessage<unknown, { 'run-progress': Progress }>;
export const executionPattern = /^arn:aws:states:us-east-1:(?:\d{12}:execution:edgartools-load|690839588395:execution:edgartools-prod-load-run):[A-Za-z0-9_-]{1,80}$/;
