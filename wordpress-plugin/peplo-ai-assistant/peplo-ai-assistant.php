<?php
/**
 * Plugin Name:       PEPLO AI Assistant
 * Plugin URI:        https://peplo-ai.com
 * Description:       AI shopping assistant for WooCommerce: recommends products, answers shopper questions in Arabic and English, and offers virtual try-on. Connect your store in one click.
 * Version:           1.0.0
 * Requires at least: 6.0
 * Requires PHP:      7.4
 * Requires Plugins:  woocommerce
 * Author:            Zero2One
 * Author URI:        https://peplo-ai.com
 * License:           GPL-2.0-or-later
 * License URI:       https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:       peplo-ai-assistant
 * Domain Path:       /languages
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

define( 'PEPLO_AI_VERSION', '1.0.0' );

/**
 * Base URL of the PEPLO service. Can be overridden in wp-config.php
 * (define( 'PEPLO_API_BASE', '...' )) for testing.
 */
function peplo_api_base() {
	$base = defined( 'PEPLO_API_BASE' ) ? PEPLO_API_BASE : 'https://peplo-ai.com';
	return untrailingslashit( $base );
}

function peplo_site_url() {
	return untrailingslashit( home_url() );
}

function peplo_settings_url( $args = array() ) {
	return add_query_arg( $args, admin_url( 'admin.php?page=peplo-ai-assistant' ) );
}

/**
 * POST JSON to the PEPLO service. Returns the decoded body or a WP_Error.
 */
function peplo_request( $path, $body ) {
	$response = wp_remote_post(
		peplo_api_base() . $path,
		array(
			'timeout' => 20,
			'headers' => array( 'Content-Type' => 'application/json' ),
			'body'    => wp_json_encode( $body ),
		)
	);
	if ( is_wp_error( $response ) ) {
		return new WP_Error( 'peplo_request_failed', 'network' );
	}
	$code = wp_remote_retrieve_response_code( $response );
	$data = json_decode( wp_remote_retrieve_body( $response ), true );
	if ( $code < 200 || $code >= 300 || ! is_array( $data ) || empty( $data['ok'] ) ) {
		$error = is_array( $data ) && ! empty( $data['error'] ) ? $data['error'] : 'http_' . $code;
		return new WP_Error( 'peplo_request_failed', sanitize_key( $error ) );
	}
	return $data;
}

function peplo_error_message( $code ) {
	$messages = array(
		'https_required'   => __( 'Your store address must use HTTPS to connect.', 'peplo-ai-assistant' ),
		'host_not_allowed' => __( 'PEPLO could not reach your store address from the internet.', 'peplo-ai-assistant' ),
		'busy'             => __( 'The service is busy right now. Please try again in a few minutes.', 'peplo-ai-assistant' ),
		'portal'           => __( 'Could not open the dashboard. Please try again.', 'peplo-ai-assistant' ),
	);
	return isset( $messages[ $code ] ) ? $messages[ $code ] : __( 'Could not reach the PEPLO service. Please try again.', 'peplo-ai-assistant' );
}

/* ------------------------------------------------------------------ Admin */

add_action(
	'admin_menu',
	function () {
		add_submenu_page(
			'woocommerce',
			__( 'PEPLO AI Assistant', 'peplo-ai-assistant' ),
			__( 'PEPLO AI Assistant', 'peplo-ai-assistant' ),
			'manage_woocommerce',
			'peplo-ai-assistant',
			'peplo_render_settings_page'
		);
	}
);

add_filter(
	'plugin_action_links_' . plugin_basename( __FILE__ ),
	function ( $links ) {
		array_unshift( $links, '<a href="' . esc_url( peplo_settings_url() ) . '">' . esc_html__( 'Settings', 'peplo-ai-assistant' ) . '</a>' );
		return $links;
	}
);

/** Step 1: ask PEPLO for a connection request, then send the merchant to WooCommerce's own authorization screen. */
add_action(
	'admin_post_peplo_connect',
	function () {
		if ( ! current_user_can( 'manage_woocommerce' ) ) {
			wp_die( esc_html__( 'You do not have permission to do this.', 'peplo-ai-assistant' ), '', array( 'response' => 403 ) );
		}
		check_admin_referer( 'peplo_connect' );

		$secret = bin2hex( random_bytes( 32 ) );
		$result = peplo_request(
			'/woocommerce/connect/start/',
			array(
				'site_url' => peplo_site_url(),
				'secret'   => $secret,
			)
		);
		if ( is_wp_error( $result ) ) {
			wp_safe_redirect( peplo_settings_url( array( 'peplo_error' => $result->get_error_message() ) ) );
			exit;
		}
		update_option( 'peplo_secret', $secret, false );

		$authorize = add_query_arg(
			array(
				'app_name'     => 'PEPLO AI Assistant',
				'scope'        => 'read_write',
				'user_id'      => $result['state'],
				'return_url'   => rawurlencode( peplo_settings_url( array( 'peplo_returned' => 1 ) ) ),
				'callback_url' => rawurlencode( $result['callback_url'] ),
			),
			home_url( '/wc-auth/v1/authorize' )
		);
		wp_safe_redirect( $authorize );
		exit;
	}
);

/** One-click sign-in to the merchant dashboard on peplo-ai.com. */
add_action(
	'admin_post_peplo_open_portal',
	function () {
		if ( ! current_user_can( 'manage_woocommerce' ) ) {
			wp_die( esc_html__( 'You do not have permission to do this.', 'peplo-ai-assistant' ), '', array( 'response' => 403 ) );
		}
		check_admin_referer( 'peplo_open_portal' );
		$result = peplo_request(
			'/woocommerce/connect/portal/',
			array(
				'site_url' => peplo_site_url(),
				'secret'   => (string) get_option( 'peplo_secret' ),
			)
		);
		if ( is_wp_error( $result ) || empty( $result['url'] ) ) {
			wp_safe_redirect( peplo_settings_url( array( 'peplo_error' => 'portal' ) ) );
			exit;
		}
		// phpcs:ignore WordPress.Security.SafeRedirect.wp_redirect_wp_redirect -- intentional: PEPLO dashboard
		wp_redirect( $result['url'] );
		exit;
	}
);

add_action(
	'admin_post_peplo_disconnect',
	function () {
		if ( ! current_user_can( 'manage_woocommerce' ) ) {
			wp_die( esc_html__( 'You do not have permission to do this.', 'peplo-ai-assistant' ), '', array( 'response' => 403 ) );
		}
		check_admin_referer( 'peplo_disconnect' );
		peplo_disconnect_remote();
		peplo_forget_connection();
		wp_safe_redirect( peplo_settings_url( array( 'peplo_disconnected' => 1 ) ) );
		exit;
	}
);

function peplo_disconnect_remote() {
	$secret = get_option( 'peplo_secret' );
	if ( $secret ) {
		peplo_request(
			'/woocommerce/connect/disconnect/',
			array(
				'site_url' => peplo_site_url(),
				'secret'   => $secret,
			)
		);
	}
}

function peplo_forget_connection() {
	delete_option( 'peplo_secret' );
	delete_option( 'peplo_store_key' );
	delete_transient( 'peplo_status' );
}

/** Current connection status from PEPLO (cached briefly; also stores the widget key). */
function peplo_get_status( $force = false ) {
	$secret = get_option( 'peplo_secret' );
	if ( ! $secret ) {
		return array( 'connected' => false );
	}
	if ( ! $force ) {
		$cached = get_transient( 'peplo_status' );
		if ( is_array( $cached ) ) {
			return $cached;
		}
	}
	$result = peplo_request(
		'/woocommerce/connect/status/',
		array(
			'site_url' => peplo_site_url(),
			'secret'   => $secret,
		)
	);
	if ( is_wp_error( $result ) ) {
		return array(
			'connected' => false,
			'error'     => true,
		);
	}
	if ( ! empty( $result['connected'] ) && ! empty( $result['store_key'] ) ) {
		update_option( 'peplo_store_key', sanitize_text_field( $result['store_key'] ), false );
	} else {
		delete_option( 'peplo_store_key' );
	}
	$status = array(
		'connected'     => ! empty( $result['connected'] ),
		'synced'        => ! empty( $result['synced'] ),
		'product_count' => isset( $result['product_count'] ) ? (int) $result['product_count'] : 0,
	);
	set_transient( 'peplo_status', $status, MINUTE_IN_SECONDS );
	return $status;
}

function peplo_render_settings_page() {
	if ( ! current_user_can( 'manage_woocommerce' ) ) {
		return;
	}
	$force  = isset( $_GET['peplo_returned'] ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
	$status = peplo_get_status( $force );
	// phpcs:disable WordPress.Security.NonceVerification.Recommended
	$error        = isset( $_GET['peplo_error'] ) ? peplo_error_message( sanitize_key( wp_unslash( $_GET['peplo_error'] ) ) ) : '';
	$disconnected = isset( $_GET['peplo_disconnected'] );
	// phpcs:enable
	?>
	<div class="wrap">
		<h1><?php esc_html_e( 'PEPLO AI Assistant', 'peplo-ai-assistant' ); ?></h1>

		<?php if ( $error ) : ?>
			<div class="notice notice-error"><p><?php echo esc_html( $error ); ?></p></div>
		<?php endif; ?>
		<?php if ( $disconnected ) : ?>
			<div class="notice notice-success"><p><?php esc_html_e( 'Your store was disconnected from PEPLO. You can also delete the API key named "PEPLO AI Assistant" under WooCommerce → Settings → Advanced → REST API.', 'peplo-ai-assistant' ); ?></p></div>
		<?php endif; ?>

		<?php if ( ! empty( $status['connected'] ) ) : ?>
			<div class="notice notice-success inline"><p>
				<strong><?php esc_html_e( 'Connected.', 'peplo-ai-assistant' ); ?></strong>
				<?php
				if ( ! empty( $status['synced'] ) ) {
					/* translators: %d: number of products */
					echo esc_html( sprintf( _n( '%d product synced. The assistant is live on your store.', '%d products synced. The assistant is live on your store.', $status['product_count'], 'peplo-ai-assistant' ), $status['product_count'] ) );
				} else {
					esc_html_e( 'Your products are being synced now. The assistant is already live on your store.', 'peplo-ai-assistant' );
				}
				?>
			</p></div>
			<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" target="_blank" style="display:inline-block;margin-inline-end:8px;">
				<input type="hidden" name="action" value="peplo_open_portal">
				<?php wp_nonce_field( 'peplo_open_portal' ); ?>
				<?php submit_button( __( 'Open your PEPLO dashboard', 'peplo-ai-assistant' ), 'primary', 'submit', false ); ?>
			</form>
			<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" onsubmit="return confirm('<?php echo esc_js( __( 'Disconnect your store from PEPLO? The chat assistant will be removed from your store.', 'peplo-ai-assistant' ) ); ?>');">
				<input type="hidden" name="action" value="peplo_disconnect">
				<?php wp_nonce_field( 'peplo_disconnect' ); ?>
				<?php submit_button( __( 'Disconnect', 'peplo-ai-assistant' ), 'secondary', 'submit', false ); ?>
			</form>
		<?php else : ?>
			<?php if ( ! empty( $status['error'] ) ) : ?>
				<div class="notice notice-warning inline"><p><?php esc_html_e( 'Could not check the connection right now. Please reload this page in a moment.', 'peplo-ai-assistant' ); ?></p></div>
			<?php endif; ?>
			<p><?php esc_html_e( 'Connect your store to add an AI shopping assistant that recommends your products, answers questions and offers virtual try-on.', 'peplo-ai-assistant' ); ?></p>
			<p class="description"><?php esc_html_e( 'You will be asked to approve read/write access for PEPLO on the next screen (this is WooCommerce’s standard authorization). PEPLO reads your products and orders to give accurate answers and report sales.', 'peplo-ai-assistant' ); ?></p>
			<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
				<input type="hidden" name="action" value="peplo_connect">
				<?php wp_nonce_field( 'peplo_connect' ); ?>
				<?php submit_button( __( 'Connect your store', 'peplo-ai-assistant' ) ); ?>
			</form>
		<?php endif; ?>

		<hr>
		<p class="description">
			<?php
			printf(
				/* translators: 1: privacy policy link, 2: terms link */
				esc_html__( 'By connecting you accept the %1$s and %2$s.', 'peplo-ai-assistant' ),
				'<a href="' . esc_url( peplo_api_base() . '/privacy/' ) . '" target="_blank" rel="noopener noreferrer">' . esc_html__( 'Privacy Policy', 'peplo-ai-assistant' ) . '</a>',
				'<a href="' . esc_url( peplo_api_base() . '/terms/' ) . '" target="_blank" rel="noopener noreferrer">' . esc_html__( 'Terms of Service', 'peplo-ai-assistant' ) . '</a>'
			);
			?>
		</p>
	</div>
	<?php
}

/* --------------------------------------------------------------- Frontend */

add_action(
	'wp_enqueue_scripts',
	function () {
		$key = get_option( 'peplo_store_key' );
		if ( ! $key || is_admin() ) {
			return;
		}
		// Classic (non-deferred) script: the widget reads its own <script> tag attributes.
		wp_enqueue_script( 'peplo-ai-assistant', peplo_api_base() . '/static/apitokens/embed.js', array(), null, true ); // phpcs:ignore WordPress.WP.EnqueuedResourceParameters.MissingVersion
	}
);

add_filter(
	'script_loader_tag',
	function ( $tag, $handle ) {
		if ( 'peplo-ai-assistant' !== $handle ) {
			return $tag;
		}
		$key = get_option( 'peplo_store_key' );
		return str_replace( ' src=', ' data-store-key="' . esc_attr( $key ) . '" src=', $tag );
	},
	10,
	2
);

/* ------------------------------------------------------------- Lifecycle */

add_action(
	'before_woocommerce_init',
	function () {
		if ( class_exists( \Automattic\WooCommerce\Utilities\FeaturesUtil::class ) ) {
			\Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility( 'custom_order_tables', __FILE__, true );
		}
	}
);

add_action(
	'plugins_loaded',
	function () {
		load_plugin_textdomain( 'peplo-ai-assistant', false, dirname( plugin_basename( __FILE__ ) ) . '/languages' );
	}
);
