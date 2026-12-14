import { spawnSync } from 'node:child_process';
import { readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { defineCollection } from 'astro:content';

type Project = Record<'id' | 'title' | 'summary' | 'problem' | 'role' | 'tools' | 'result', string> &
  Record<'approved' | 'self_reported', boolean> & {
    order: number;
    media: { file: string; alt: string; poster?: string }[];
    cardPhoto?: { file: string; alt: string };
    link?: string;
  };

export const collections = {
  projects: defineCollection({
    loader: (): Project[] => {
      const output = join(tmpdir(), `portfolio-${crypto.randomUUID()}.json`);
      try {
        const result = spawnSync('python', ['scripts/check_content.py', '.', output], { stdio: 'inherit' });
        if (result.error || result.status !== 0) {
          throw result.error ?? new Error('Portfolio content validation failed');
        }
        return JSON.parse(readFileSync(output, 'utf8'));
      } finally {
        rmSync(output, { force: true });
      }
    },
  }),
};
