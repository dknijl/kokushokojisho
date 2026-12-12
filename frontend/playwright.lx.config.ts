import {defineConfig} from '@playwright/test';
if(!process.env.BASE_URL?.includes('kojimaru-test-web-'))throw new Error('Disposable integration web service required');
export default defineConfig({testDir:'./tests/integration',use:{baseURL:process.env.BASE_URL,screenshot:'only-on-failure'},reporter:'list',workers:1,outputDir:'test-results-lx'});
