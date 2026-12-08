import React from 'react';

export default function ContractBadge({ vendor }) {
  if (!vendor) return null;

  // Determine if vendor has a contract
  const hasContract = Boolean(
    vendor.contract_id ||
    vendor.contract_start ||
    vendor.contract_end ||
    (vendor.contract_status && vendor.contract_status !== 'None')
  );
  if (!hasContract) return null;

  // 1. Expired (status Expired or days_left < 0)
  if (
    vendor.contract_status === 'Expired' ||
    (vendor.days_left !== null && vendor.days_left !== undefined && vendor.days_left < 0)
  ) {
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-red-100 text-red-700 border border-red-200">
        Expired
      </span>
    );
  }

  // 2. Expiring soon (0 to 30 days left)
  const isExpiring = vendor.expiring_soon || (
    vendor.days_left !== null && vendor.days_left !== undefined && vendor.days_left >= 0 && vendor.days_left <= 30
  );
  if (isExpiring) {
    const text = vendor.days_left === 0 ? 'Expires today' : `Expires in ${vendor.days_left} days`;
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-100 text-amber-700 border border-amber-200">
        {text}
      </span>
    );
  }

  // 3. Active otherwise
  return (
    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-green-100 text-green-700 border border-green-200">
      Active
    </span>
  );
}
