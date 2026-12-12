import {test as base,expect} from '@playwright/test';
// All cases share one container IP. Let both nginx buckets drain between
// independent scenarios (burst 20 / 10r/s and burst 4 / 2r/s). Production limits
// remain enabled, including the scenario that intentionally verifies HTTP 429.
export const test=base.extend<{rateLimitRecovery:void}>({
 rateLimitRecovery:[async({},use)=>{await new Promise(resolve=>setTimeout(resolve,2200));await use();},{auto:true}],
});
export {expect};
