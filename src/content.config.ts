import { spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { defineCollection } from 'astro:content';

type Project = Record<'title' | 'problem' | 'role' | 'tools' | 'result', string> & {
  id: string;
  order: number;
  approved: boolean;
  self_reported: boolean;
  media: { file: string; alt: string; poster?: string }[];
  link?: string;
};

export const collections = {
  projects: defineCollection({
    loader: (): Project[] => {
      const output = join(tmpdir(), `portfolio-${randomUUID()}.json`);
      try {
        const result = spawnSync('python', ['scripts/check_content.py', '.', output], { stdio: 'inherit' });
        if (result.error) throw result.error;
        if (result.status !== 0) throw new Error('Portfolio content validation failed');
        return JSON.parse(readFileSync(output, 'utf8'));
      } finally {
        rmSync(output, { force: true });
      }
    },
  }),
};
