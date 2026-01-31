/**
 * Button variants for FIZI
 * Sporty, futuristic styling with glow effects
 */

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  disabled = false,
  loading = false,
  icon = null,
  iconPosition = 'left',
  fullWidth = false,
  className = '',
  ...props
}) {
  const baseStyles = `
    inline-flex items-center justify-center gap-2
    font-semibold rounded-lg
    transition-all duration-200
    disabled:opacity-50 disabled:cursor-not-allowed
    focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-carbon-950
  `;

  const variantStyles = {
    primary: `
      bg-gradient-to-r from-fizi-600 to-fizi-500
      hover:from-fizi-500 hover:to-fizi-400
      text-white shadow-glow-red
      hover:shadow-glow-red-lg
      focus:ring-fizi-500
    `,
    secondary: `
      bg-carbon-800 border border-carbon-700
      hover:bg-carbon-700 hover:border-carbon-600
      text-white
      focus:ring-carbon-500
    `,
    outline: `
      border-2 border-fizi-500
      hover:bg-fizi-500/10
      text-fizi-400 hover:text-fizi-300
      focus:ring-fizi-500
    `,
    ghost: `
      hover:bg-carbon-800
      text-carbon-300 hover:text-white
      focus:ring-carbon-500
    `,
    success: `
      bg-gradient-to-r from-pulse-600 to-pulse-500
      hover:from-pulse-500 hover:to-pulse-400
      text-white shadow-glow-green
      focus:ring-pulse-500
    `,
    danger: `
      bg-gradient-to-r from-fizi-700 to-fizi-600
      hover:from-fizi-600 hover:to-fizi-500
      text-white
      focus:ring-fizi-500
    `,
  };

  const sizeStyles = {
    sm: 'px-3 py-1.5 text-sm',
    md: 'px-4 py-2 text-sm',
    lg: 'px-6 py-3 text-base',
    xl: 'px-8 py-4 text-lg',
  };

  return (
    <button
      className={`
        ${baseStyles}
        ${variantStyles[variant]}
        ${sizeStyles[size]}
        ${fullWidth ? 'w-full' : ''}
        ${className}
      `}
      disabled={disabled || loading}
      {...props}
    >
      {loading && (
        <svg className="animate-spin h-4 w-4" fill="none" viewBox="0 0 24 24">
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
          />
        </svg>
      )}
      {!loading && icon && iconPosition === 'left' && icon}
      {children}
      {!loading && icon && iconPosition === 'right' && icon}
    </button>
  );
}

/**
 * IconButton - Circular button for icons
 */
export function IconButton({
  children,
  variant = 'ghost',
  size = 'md',
  disabled = false,
  className = '',
  ...props
}) {
  const baseStyles = `
    inline-flex items-center justify-center
    rounded-full
    transition-all duration-200
    disabled:opacity-50 disabled:cursor-not-allowed
    focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-carbon-950
  `;

  const variantStyles = {
    primary: 'bg-fizi-500 hover:bg-fizi-400 text-white focus:ring-fizi-500',
    secondary: 'bg-carbon-800 hover:bg-carbon-700 text-white focus:ring-carbon-500',
    ghost: 'hover:bg-carbon-800 text-carbon-300 hover:text-white focus:ring-carbon-500',
    danger: 'bg-fizi-600 hover:bg-fizi-500 text-white focus:ring-fizi-500',
  };

  const sizeStyles = {
    sm: 'w-8 h-8',
    md: 'w-10 h-10',
    lg: 'w-12 h-12',
  };

  return (
    <button
      className={`
        ${baseStyles}
        ${variantStyles[variant]}
        ${sizeStyles[size]}
        ${className}
      `}
      disabled={disabled}
      {...props}
    >
      {children}
    </button>
  );
}

/**
 * ButtonGroup - Container for grouped buttons
 */
export function ButtonGroup({ children, className = '' }) {
  return (
    <div className={`inline-flex rounded-lg overflow-hidden ${className}`}>
      {children}
    </div>
  );
}

export default Button;
