import { expect, test } from 'vitest';
test('frontend toolchain supports application URLs', () => { expect(new URL('/projects', 'http://localhost').pathname).toBe('/projects'); });
