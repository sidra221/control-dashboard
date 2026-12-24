<?php
/**
 * Runs when the plugin is deleted from the Plugins screen:
 * disconnect the store from PEPLO (best effort) and remove local options.
 */

if ( ! defined( 'WP_UNINSTALL_PLUGIN' ) ) {
	exit;
}

$peplo_secret = get_option( 'peplo_secret' );
if ( $peplo_secret ) {
	$peplo_base = defined( 'PEPLO_API_BASE' ) ? untrailingslashit( PEPLO_API_BASE ) : 'https://peplo-ai.com';
	wp_remote_post(
		$peplo_base . '/woocommerce/connect/disconnect/',
		array(
			'timeout' => 10,
			'headers' => array( 'Content-Type' => 'application/json' ),
			'body'    => wp_json_encode(
				array(
					'site_url' => untrailingslashit( home_url() ),
					'secret'   => $peplo_secret,
				)
			),
		)
	);
}

delete_option( 'peplo_secret' );
delete_option( 'peplo_store_key' );
delete_transient( 'peplo_status' );
