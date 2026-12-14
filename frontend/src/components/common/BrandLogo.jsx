export default function BrandLogo({
  size = 'md',
  showText = true,
  darkText = false,
  className = '',
}) {
  const iconBoxSizes = {
    sm: 'w-9 h-9 p-1 rounded-xl',
    md: 'w-11 h-11 p-1 rounded-2xl',
    lg: 'w-12 h-12 p-1.5 rounded-2xl',
  }

  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <div
        className={`bg-white border border-[#ECE8E3] shadow-sm flex items-center justify-center shrink-0 overflow-hidden ${
          iconBoxSizes[size] || iconBoxSizes.md
        }`}
      >
        <img
          src="/verilens-logo.png"
          alt="VeriLens"
          className="w-full h-full object-contain"
        />
      </div>
      {showText && (
        <div>
          <div
            className={`font-bold tracking-tight leading-none ${
              size === 'lg' ? 'text-2xl' : size === 'sm' ? 'text-base' : 'text-lg'
            } ${darkText ? 'text-[#252525]' : 'text-white'}`}
          >
            VeriLens
          </div>
          <div
            className={`text-[11px] mt-1 ${
              darkText ? 'text-[#777777]' : 'text-neutral-400'
            }`}
          >
            Trust What AI Tells You
          </div>
        </div>
      )}
    </div>
  )
}
